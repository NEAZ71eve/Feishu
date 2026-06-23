import { useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, setToken } from "../api/client";

export function Login() {
  const [params] = useSearchParams();
  const nav = useNavigate();
  useEffect(() => {
    const code = params.get("code");
    if (code) {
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
