import { useState, useCallback } from "react";
import Login from "./pages/Login";
import Chat from "./pages/Chat";
import type { User } from "./types";

function getStoredUser(): User | null {
  try {
    const raw = localStorage.getItem("user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export default function App() {
  const [user, setUser] = useState<User | null>(getStoredUser);

  const handleLogin = useCallback((u: User) => {
    localStorage.setItem("user", JSON.stringify(u));
    setUser(u);
  }, []);

  const handleLogout = useCallback(() => {
    localStorage.removeItem("user");
    setUser(null);
  }, []);

  if (!user) return <Login onLogin={handleLogin} />;
  return <Chat user={user} onLogout={handleLogout} />;
}
