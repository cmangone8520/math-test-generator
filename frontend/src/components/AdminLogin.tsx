/**
 * Admin login / first-time setup form.
 *
 * On mount, checks whether an admin account exists.  If not, shows the
 * account creation flow ("setup" mode); otherwise, shows the login form.
 * After successful auth, passes the JWT token and username to the parent.
 */

import { useState, useEffect } from "react";
import { adminStatus, adminSetup, adminLogin } from "../api";
import { Shield, LogIn, UserPlus } from "lucide-react";

interface AdminLoginProps {
  onAuthenticated: (token: string, username: string) => void;
  onCancel: () => void;
}

export default function AdminLogin({ onAuthenticated, onCancel }: AdminLoginProps) {
  const [mode, setMode] = useState<"loading" | "login" | "setup">("loading");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [setupCode, setSetupCode] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    checkAdminExists();
  }, []);

  const checkAdminExists = async () => {
    try {
      const { admin_exists } = await adminStatus();
      setMode(admin_exists ? "login" : "setup");
    } catch {
      setError("Failed to connect to server");
      setMode("login");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      const result = mode === "setup"
        ? await adminSetup(username, password, setupCode)
        : await adminLogin(username, password);
      onAuthenticated(result.access_token, result.username);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  if (mode === "loading") {
    return (
      <div className="max-w-md mx-auto text-center py-16">
        <div className="text-gray-500">Loading...</div>
      </div>
    );
  }

  return (
    <div className="max-w-md mx-auto">
      <div className="bg-white rounded-2xl shadow-lg border border-gray-100 overflow-hidden">
        <div className="bg-gradient-to-r from-amber-600 to-orange-600 px-8 py-6">
          <div className="flex items-center gap-3">
            <Shield className="text-white" size={28} />
            <div>
              <h2 className="text-2xl font-bold text-white">
                {mode === "setup" ? "Admin Setup" : "Admin Login"}
              </h2>
              <p className="text-amber-100 mt-1">
                {mode === "setup"
                  ? "Create your admin account"
                  : "Sign in to view allowance data"}
              </p>
            </div>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-8 space-y-5">
          {mode === "setup" && (
            <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 text-sm text-amber-800">
              No admin account exists yet. Create one to access the allowance dashboard.
              Enter the one-time setup code printed in the backend console.
            </div>
          )}

          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-sm text-red-700">
              {error}
            </div>
          )}

          {mode === "setup" && (
            <div>
              <label className="flex items-center gap-2 text-sm font-semibold text-gray-700 mb-2">
                Setup Code
              </label>
              <input
                type="text"
                value={setupCode}
                onChange={(e) => setSetupCode(e.target.value)}
                placeholder="Code from the backend console"
                required
                autoComplete="off"
                className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors"
              />
            </div>
          )}

          <div>
            <label className="flex items-center gap-2 text-sm font-semibold text-gray-700 mb-2">
              Username
            </label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter username"
              required
              minLength={3}
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors"
            />
          </div>

          <div>
            <label className="flex items-center gap-2 text-sm font-semibold text-gray-700 mb-2">
              Password
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
              required
              minLength={6}
              className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors"
            />
          </div>

          <div className="flex gap-3 pt-2">
            <button
              type="submit"
              disabled={submitting}
              className="flex-1 flex items-center justify-center gap-2 px-6 py-3 bg-gradient-to-r from-amber-600 to-orange-600 text-white rounded-xl font-semibold hover:from-amber-700 hover:to-orange-700 transition-all shadow-md disabled:opacity-50"
            >
              {mode === "setup" ? (
                <>
                  <UserPlus size={18} />
                  {submitting ? "Creating..." : "Create Admin"}
                </>
              ) : (
                <>
                  <LogIn size={18} />
                  {submitting ? "Signing in..." : "Sign In"}
                </>
              )}
            </button>
            <button
              type="button"
              onClick={onCancel}
              className="px-6 py-3 bg-gray-100 text-gray-700 rounded-xl font-semibold hover:bg-gray-200 transition-colors"
            >
              Cancel
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
