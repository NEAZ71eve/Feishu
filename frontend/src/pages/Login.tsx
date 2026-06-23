import { useEffect, useRef } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, setToken } from "../api/client";

export function Login() {
  const [params] = useSearchParams();
  const nav = useNavigate();
  // OAuth code 是一次性的：React StrictMode 开发模式会双调用 effect，
  // 重复调 /api/auth/login 会让飞书返回 "code has been used"。用 ref 守卫。
  const calledRef = useRef(false);
  useEffect(() => {
    const code = params.get("code");
    if (code && !calledRef.current) {
      calledRef.current = true;
      api.login(code).then((r) => {
        setToken(r.token);
        nav("/search");
      });
    }
  }, [params, nav]);

  const mockLogin = () => (window.location.href = "/login?code=code");

  return (
    <div style={{ padding: 40 }}>
      <h1>飞书知识库</h1>
      <p>飞书内会自动免登；本页用于独立浏览器调试。</p>
      <button onClick={mockLogin}>Mock 登录</button>
    </div>
  );
}
