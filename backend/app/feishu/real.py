import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import Settings
from app.feishu.base import DeptInfo, DocMeta, UserContact, UserInfo


def _epoch_to_iso(v: str | None) -> str | None:
    """飞书 modified_time 可能是 epoch 秒/毫秒字符串，也可能是 ISO；统一成 naive ISO。"""
    if not v:
        return None
    try:
        n = int(v)
    except (TypeError, ValueError):
        return v  # 已是 ISO 或未知格式，原样返回
    if n > 1_000_000_000_000:  # 毫秒
        n //= 1000
    return datetime.fromtimestamp(n, tz=timezone.utc).replace(tzinfo=None).isoformat()


def _hdr(headers: dict[str, str], name: str) -> str:
    """大小写不敏感取 header 值（FastAPI request.headers 经 dict() 后键名小写）。"""
    return headers.get(name) or headers.get(name.title()) or ""


class RealProvider:
    def __init__(self, settings: Settings) -> None:
        self.s = settings
        self._tenant_token: str | None = None
        self._token_expire: float = 0.0

    @property
    def base(self) -> str:
        return "https://open.feishu.cn/open-apis"

    def _tenant_access_token(self) -> str:
        # 缓存 tenant token 直到接近过期（飞书 expire，秒），避免每请求刷新；
        # lru_cache 使 provider 跨请求复用，故必须显式按 expire 失效，否则 ~2h 后同步全 401。
        if self._tenant_token and self._token_expire and time.time() < self._token_expire:
            return self._tenant_token
        r = httpx.post(
            f"{self.base}/auth/v3/tenant_access_token/internal",
            json={"app_id": self.s.feishu_app_id, "app_secret": self.s.feishu_app_secret},
            timeout=10,
        )
        r.raise_for_status()
        body = r.json()
        self._tenant_token = body["tenant_access_token"]
        expire = body.get("expire", 7200)
        self._token_expire = time.time() + expire - 60  # 60s 安全余量
        return self._tenant_token

    def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._tenant_access_token()}"}

    def exchange_oauth(self, code: str) -> UserInfo:
        r = httpx.post(
            f"{self.base}/authen/v1/access_token",
            headers=self._auth_headers(),
            json={"grant_type": "authorization_code", "code": code},
            timeout=10,
        )
        r.raise_for_status()
        body = r.json()
        data = body.get("data")
        if not isinstance(data, dict):
            # 飞书 authen/v1/access_token 错误响应或非标准结构顶层无 data，
            # 抛出含完整响应体的可诊断错误（避免 KeyError 黑盒）。
            raise RuntimeError(f"authen/v1/access_token unexpected response: {body}")
        # authen 响应在部分应用类型下可能不含 user_id（仅 open_id/union_id）——回退 open_id，
        # 避免 KeyError 导致登录失败。user_id 存在时优先用 user_id。
        return UserInfo(
            feishu_user_id=data.get("user_id") or data.get("open_id"),
            name=data.get("name") or "",
            dept_id=data.get("dept_id"),
            feishu_open_id=data.get("open_id"),
        )

    def list_departments(self) -> list[DeptInfo]:
        out: list[DeptInfo] = []
        page_token = ""
        while True:
            prev = page_token
            params: dict[str, Any] = {"page_size": 50}
            if page_token:
                params["page_token"] = page_token
            r = httpx.get(
                f"{self.base}/contact/v3/departments",
                headers=self._auth_headers(), params=params, timeout=10,
            )
            r.raise_for_status()
            d = r.json()["data"]
            for item in d.get("items", []):
                out.append(DeptInfo(
                    feishu_dept_id=item["department_id"],
                    name=item.get("name", ""),
                    parent_feishu_id=item.get("parent_id"),
                ))
            page_token = d.get("page_token", "")
            if not d.get("has_more"):
                break
            # 死循环守卫：has_more=True 但 page_token 与上一轮相同（飞书未推进分页），强制退出。
            # 注意：先收集本页 items 再 break——本页可能是唯一数据，不得丢弃。
            if page_token == prev:
                break
        return out

    def list_users(self) -> list[UserContact]:
        out: list[UserContact] = []
        page_token = ""
        while True:
            prev = page_token
            params: dict[str, Any] = {"page_size": 50}
            if page_token:
                params["page_token"] = page_token
            r = httpx.get(
                f"{self.base}/contact/v3/users",
                headers=self._auth_headers(), params=params, timeout=10,
            )
            r.raise_for_status()
            d = r.json()["data"]
            for item in d.get("items", []):
                # 真实 /contact/v3/users 在应用通讯录权限范围/权限不足时，可能只返回
                # open_id/union_id 而缺 user_id/name/department_ids/status——全部用 .get 容错，
                # user_id 缺失时回退 open_id（User.feishu_user_id 非空约束），name 缺失用空串。
                dept_ids = item.get("department_ids") or []
                out.append(UserContact(
                    feishu_user_id=item.get("user_id") or item.get("open_id"),
                    name=item.get("name") or "",
                    feishu_dept_id=dept_ids[0] if dept_ids else None,
                    active=(item.get("status") or {}).get("is_activated", True),
                    feishu_open_id=item.get("open_id"),
                ))
            page_token = d.get("page_token", "")
            if not d.get("has_more"):
                break
            # 死循环守卫：飞书异常返回 has_more=True 但 page_token 与上一轮相同（未推进分页），
            # 强制退出。注意：先收集本页 items 再 break——本页可能是唯一数据，不得丢弃。
            if page_token == prev:
                break
        return out

    def list_folder_docs(self, folder_token: str) -> list[DocMeta]:
        r = httpx.get(
            f"{self.base}/drive/v1/files",
            headers=self._auth_headers(),
            params={"folder_token": folder_token, "page_size": 50},
            timeout=10,
        )
        r.raise_for_status()
        out: list[DocMeta] = []
        for item in r.json().get("data", {}).get("files", []):
            ftype = {"doc": "docx", "docx": "docx", "sheet": "sheet", "wiki": "wiki"}.get(item["type"], "docx")
            out.append(DocMeta(
                token=item["token"], doc_type=ftype, title=item.get("name", ""),
                url=f"https://feishu.cn/{item['type']}/{item['token']}",
                author_feishu_id=None, updated_at=_epoch_to_iso(item.get("modified_time")),
            ))
        return out

    def get_doc_content(self, doc_token: str, doc_type: str) -> str:
        if doc_type == "sheet":
            return "[sheet 内容抽取略]"
        r = httpx.get(
            f"{self.base}/docx/v1/documents/{doc_token}/raw_content",
            headers=self._auth_headers(), timeout=10,
        )
        r.raise_for_status()
        return r.json().get("data", {}).get("content", "")

    def send_message(self, feishu_user_id: str, card: dict[str, Any]) -> None:
        r = httpx.post(
            f"{self.base}/im/v1/messages?receive_id_type=open_id",
            headers=self._auth_headers(),
            json={"receive_id": feishu_user_id, "msg_type": "interactive",
                  "content": json.dumps(card)},
            timeout=10,
        )
        self._log_im_result("send_message", feishu_user_id, r)

    def reply_message(self, message_id: str, card: dict[str, Any]) -> None:
        # 联调实测：bot 主动 send_message 给用户 p2p 触发 230101（飞书限制 bot 主动发消息）。
        # 正确路径是用 message_id 回复用户消息：POST /im/v1/messages/{message_id}/reply，
        # body 为 {msg_type, content}（无 receive_id）。reply 不受 230101 限制。
        r = httpx.post(
            f"{self.base}/im/v1/messages/{message_id}/reply",
            headers=self._auth_headers(),
            json={"msg_type": "interactive", "content": json.dumps(card)},
            timeout=10,
        )
        self._log_im_result("reply_message", message_id, r)

    @staticmethod
    def _log_im_result(action: str, target: str, r: httpx.Response) -> None:
        # 安全解析飞书业务码：响应体可能非 JSON（网关 502/HTML 错误页），不得让
        # r.json() 抛异常吃掉整个 webhook。code!=0 记 ERROR（reply/send 失败可见），
        # code==0 记 INFO。不抛异常——避免对永久性失败（230101/过期 message_id）触发
        # 飞书 webhook 重试风暴。
        import logging
        log = logging.getLogger("bot.webhook")
        code: object = "?"
        try:
            code = r.json().get("code")
        except Exception:
            pass
        msg = f"{action} target={target} status={r.status_code} code={code}"
        if code == 0:
            log.info(msg)
        else:
            log.error("%s body=%s", msg, r.text[:200])

    def verify_webhook(self, headers: dict[str, str], body: bytes) -> dict[str, Any]:
        # opt-in 安全校验：仅在配置了对应密钥时启用，本地空配置开发可跳过。
        raw = json.loads(body)
        enc = raw.get("encrypt") if isinstance(raw, dict) else None

        # 签名校验：配置了 encrypt_key 时，飞书会对所有事件（含 url_verification）签名。
        # 强制要求 X-Lark-Signature 存在且匹配——缺失即拒，防止伪造者通过省略头部绕过。
        if self.s.feishu_encrypt_key:
            sig = _hdr(headers, "x-lark-signature")
            ts = _hdr(headers, "x-lark-request-timestamp")
            nonce = _hdr(headers, "x-lark-request-nonce")
            expected = hashlib.sha256(
                f"{ts}{nonce}{self.s.feishu_encrypt_key}".encode() + body
            ).hexdigest()
            if not sig or not hmac.compare_digest(expected, sig):
                raise PermissionError("invalid or missing X-Lark-Signature")

        if enc and self.s.feishu_encrypt_key:
            raw = json.loads(self._decrypt(enc))

        # verification_token 校验：配置了 token 时，载荷须含匹配的 token 字段——缺失即拒。
        if self.s.feishu_verification_token:
            token = raw.get("token") if isinstance(raw, dict) else None
            if not token or token != self.s.feishu_verification_token:
                raise PermissionError("invalid or missing verification token")
        return raw

    def _decrypt(self, encrypt: str) -> str:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        from cryptography.hazmat.primitives import padding as sympad

        key = hashlib.sha256(self.s.feishu_encrypt_key.encode()).digest()
        data = base64.b64decode(encrypt)
        iv, ciphertext = data[:16], data[16:]
        decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        padded = decryptor.update(ciphertext) + decryptor.finalize()
        # 用 cryptography 的 PKCS7 unpadder 校验填充合法性——非法填充抛 ValueError，
        # 避免手动切片在篡改密文上静默返回乱码。
        unpadder = sympad.PKCS7(128).unpadder()
        return (unpadder.update(padded) + unpadder.finalize()).decode()
