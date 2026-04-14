/**
 * Root application component.
 *
 * Manages top-level navigation state and renders the appropriate view
 * (home, math test flow, spelling test flow, admin dashboard, etc.).
 * Admin JWT tokens are persisted in localStorage and verified on mount.
 */

import { useState, useCallback, useEffect } from "react";
import CreateTest from "./components/CreateTest";
import TakeTest from "./components/TakeTest";
import TestResults from "./components/TestResults";
import TestHistory from "./components/TestHistory";
import CreateSpellingTest from "./components/CreateSpellingTest";
import TakeSpellingTest from "./components/TakeSpellingTest";
import SpellingResults from "./components/SpellingResults";
import SpellingHistory from "./components/SpellingHistory";
import AdminLogin from "./components/AdminLogin";
import AllowanceDashboard from "./components/AllowanceDashboard";
import AllowanceWidget from "./components/AllowanceWidget";
import { retakeTest, retakeSpellingTest, adminVerify, type Test, type SpellingTest } from "./api";
import { Calculator, Plus, History, Shield, DollarSign, BookOpen } from "lucide-react";

/** All possible top-level views in the single-page app. */
type View = "home" | "create" | "test" | "results" | "history" | "spelling-create" | "spelling-test" | "spelling-results" | "spelling-history" | "admin-login" | "allowance";

function App() {
  const [view, setView] = useState<View>("home");
  const [currentTest, setCurrentTest] = useState<Test | null>(null);
  const [completedTest, setCompletedTest] = useState<Test | null>(null);
  const [historyRefresh, setHistoryRefresh] = useState(0);
  const [currentSpellingTest, setCurrentSpellingTest] = useState<SpellingTest | null>(null);
  const [completedSpellingTest, setCompletedSpellingTest] = useState<SpellingTest | null>(null);
  const [spellingHistoryRefresh, setSpellingHistoryRefresh] = useState(0);
  const [adminToken, setAdminToken] = useState<string | null>(null);
  const [adminUsername, setAdminUsername] = useState<string | null>(null);
  const [allowanceName, setAllowanceName] = useState("");
  const [allowanceLookup, setAllowanceLookup] = useState<string | null>(null);

  // Restore admin session from localStorage on mount
  useEffect(() => {
    const savedToken = localStorage.getItem("admin_token");
    const savedUsername = localStorage.getItem("admin_username");
    if (savedToken && savedUsername) {
      adminVerify(savedToken)
        .then(() => {
          setAdminToken(savedToken);
          setAdminUsername(savedUsername);
        })
        .catch(() => {
          localStorage.removeItem("admin_token");
          localStorage.removeItem("admin_username");
        });
    }
  }, []);

  const handleAdminAuthenticated = (token: string, username: string) => {
    setAdminToken(token);
    setAdminUsername(username);
    localStorage.setItem("admin_token", token);
    localStorage.setItem("admin_username", username);
    setView("allowance");
  };

  const handleAdminLogout = () => {
    setAdminToken(null);
    setAdminUsername(null);
    localStorage.removeItem("admin_token");
    localStorage.removeItem("admin_username");
    setView("home");
  };

  const handleTestCreated = (test: Test) => {
    setCurrentTest(test);
    setView("test");
  };

  const handleTestSubmitted = (result: Test) => {
    setCompletedTest(result);
    setHistoryRefresh((prev) => prev + 1);
    setView("results");
  };

  const handleRetake = useCallback(async () => {
    if (!completedTest) return;
    try {
      const newTest = await retakeTest(completedTest.id);
      setCurrentTest(newTest);
      setView("test");
    } catch {
      console.error("Failed to retake test");
    }
  }, [completedTest]);

  const handleViewTestFromHistory = (test: Test) => {
    setCompletedTest(test);
    setView("results");
  };

  const handleRetakeFromHistory = (test: Test) => {
    setCurrentTest(test);
    setView("test");
  };

  // Spelling handlers
  const handleSpellingTestCreated = (test: SpellingTest) => {
    setCurrentSpellingTest(test);
    setView("spelling-test");
  };

  const handleSpellingTestSubmitted = (result: SpellingTest) => {
    setCompletedSpellingTest(result);
    setSpellingHistoryRefresh((prev) => prev + 1);
    setView("spelling-results");
  };

  const handleSpellingRetake = useCallback(async () => {
    if (!completedSpellingTest) return;
    try {
      const newTest = await retakeSpellingTest(completedSpellingTest.id);
      setCurrentSpellingTest(newTest);
      setView("spelling-test");
    } catch {
      console.error("Failed to retake spelling test");
    }
  }, [completedSpellingTest]);

  const handleViewSpellingTestFromHistory = (test: SpellingTest) => {
    setCompletedSpellingTest(test);
    setView("spelling-results");
  };

  const handleRetakeSpellingFromHistory = (test: SpellingTest) => {
    setCurrentSpellingTest(test);
    setView("spelling-test");
  };

  const goHome = () => {
    setView("home");
    setCurrentTest(null);
    setCompletedTest(null);
    setCurrentSpellingTest(null);
    setCompletedSpellingTest(null);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50">
      {/* Header */}
      <header className="bg-white shadow-sm border-b border-gray-100">
        <div className="max-w-4xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <button
              onClick={goHome}
              className="flex items-center gap-3 hover:opacity-80 transition-opacity"
            >
              <div className="bg-gradient-to-r from-blue-600 to-indigo-600 p-2 rounded-xl">
                <Calculator className="text-white" size={24} />
              </div>
              <div>
                <h1 className="text-xl font-bold text-gray-800">
                  Math Test Generator
                </h1>
                <p className="text-xs text-gray-500">
                  Practice makes perfect
                </p>
              </div>
            </button>
            <nav className="flex gap-2">
              <button
                onClick={() => setView("create")}
                className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-blue-600 bg-blue-50 rounded-lg hover:bg-blue-100 transition-colors"
              >
                <Plus size={16} />
                Math
              </button>
              <button
                onClick={() => setView("spelling-create")}
                className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-amber-600 bg-amber-50 rounded-lg hover:bg-amber-100 transition-colors"
              >
                <BookOpen size={16} />
                Spelling
              </button>
              <button
                onClick={() => {
                  setHistoryRefresh((prev) => prev + 1);
                  setView("history");
                }}
                className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-violet-600 bg-violet-50 rounded-lg hover:bg-violet-100 transition-colors"
              >
                <History size={16} />
                Math History
              </button>
              <button
                onClick={() => {
                  setSpellingHistoryRefresh((prev) => prev + 1);
                  setView("spelling-history");
                }}
                className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-orange-600 bg-orange-50 rounded-lg hover:bg-orange-100 transition-colors"
              >
                <History size={16} />
                Spelling History
              </button>
              <button
                onClick={() => {
                  if (adminToken) {
                    setView("allowance");
                  } else {
                    setView("admin-login");
                  }
                }}
                className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-gray-600 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors"
              >
                <Shield size={16} />
                Admin
              </button>
            </nav>
          </div>
        </div>
      </header>

      {/* Main content */}
      <main className="max-w-4xl mx-auto px-6 py-8">
        {view === "home" && (
          <div className="text-center py-16">
            <div className="bg-gradient-to-r from-blue-600 to-indigo-600 w-20 h-20 rounded-2xl flex items-center justify-center mx-auto mb-6">
              <Calculator className="text-white" size={40} />
            </div>
            <h2 className="text-3xl font-bold text-gray-800 mb-3">
              Welcome to Math Test Generator
            </h2>
            <p className="text-gray-500 text-lg mb-8 max-w-md mx-auto">
              Generate age-appropriate math tests, track progress, and improve
              skills over time.
            </p>
            <div className="flex gap-4 justify-center flex-wrap">
              <button
                onClick={() => setView("create")}
                className="flex items-center gap-2 px-8 py-4 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl font-semibold hover:from-blue-700 hover:to-indigo-700 transition-all shadow-lg hover:shadow-xl text-lg"
              >
                <Calculator size={22} />
                Math Test
              </button>
              <button
                onClick={() => setView("spelling-create")}
                className="flex items-center gap-2 px-8 py-4 bg-gradient-to-r from-amber-500 to-orange-500 text-white rounded-xl font-semibold hover:from-amber-600 hover:to-orange-600 transition-all shadow-lg hover:shadow-xl text-lg"
              >
                <BookOpen size={22} />
                Spelling Test
              </button>
              <button
                onClick={() => {
                  setHistoryRefresh((prev) => prev + 1);
                  setView("history");
                }}
                className="flex items-center gap-2 px-8 py-4 bg-white text-violet-600 border-2 border-violet-200 rounded-xl font-semibold hover:bg-violet-50 transition-colors text-lg"
              >
                <History size={22} />
                View History
              </button>
            </div>

            {/* My Allowance lookup */}
            <div className="mt-12 max-w-md mx-auto">
              <div className="bg-white rounded-xl shadow-md border border-gray-100 p-6">
                <div className="flex items-center gap-2 mb-3">
                  <DollarSign size={20} className="text-emerald-600" />
                  <h3 className="font-semibold text-gray-800">My Allowance</h3>
                </div>
                <p className="text-gray-500 text-sm mb-4">
                  Enter your name to see your allowance earned from tests.
                </p>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (allowanceName.trim()) {
                      setAllowanceLookup(allowanceName.trim());
                    }
                  }}
                  className="flex gap-2"
                >
                  <input
                    type="text"
                    value={allowanceName}
                    onChange={(e) => setAllowanceName(e.target.value)}
                    placeholder="Your name"
                    className="flex-1 px-4 py-2 border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent text-sm"
                  />
                  <button
                    type="submit"
                    disabled={!allowanceName.trim()}
                    className="px-4 py-2 bg-emerald-600 text-white rounded-lg font-medium text-sm hover:bg-emerald-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    Check
                  </button>
                </form>
                {allowanceLookup && (
                  <div className="mt-4">
                    <AllowanceWidget studentName={allowanceLookup} />
                  </div>
                )}
              </div>
            </div>

            {/* Feature cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-16 text-left">
              <div className="bg-white p-6 rounded-xl shadow-md border border-gray-100">
                <div className="bg-green-100 w-12 h-12 rounded-xl flex items-center justify-center mb-4">
                  <span className="text-2xl">🎯</span>
                </div>
                <h3 className="font-semibold text-gray-800 mb-2">
                  Age-Appropriate
                </h3>
                <p className="text-gray-500 text-sm">
                  Problems are generated based on grade level with appropriate
                  difficulty and operations.
                </p>
              </div>
              <div className="bg-white p-6 rounded-xl shadow-md border border-gray-100">
                <div className="bg-blue-100 w-12 h-12 rounded-xl flex items-center justify-center mb-4">
                  <span className="text-2xl">📊</span>
                </div>
                <h3 className="font-semibold text-gray-800 mb-2">
                  Track Progress
                </h3>
                <p className="text-gray-500 text-sm">
                  Review past tests with detailed results showing correct and
                  incorrect answers.
                </p>
              </div>
              <div className="bg-white p-6 rounded-xl shadow-md border border-gray-100">
                <div className="bg-purple-100 w-12 h-12 rounded-xl flex items-center justify-center mb-4">
                  <span className="text-2xl">🔄</span>
                </div>
                <h3 className="font-semibold text-gray-800 mb-2">
                  Retake Tests
                </h3>
                <p className="text-gray-500 text-sm">
                  Retake any previous test with new problems at the same
                  difficulty level.
                </p>
              </div>
            </div>
          </div>
        )}

        {view === "create" && <CreateTest onTestCreated={handleTestCreated} />}

        {view === "test" && currentTest && (
          <TakeTest
            test={currentTest}
            onTestSubmitted={handleTestSubmitted}
            onCancel={goHome}
          />
        )}

        {view === "results" && completedTest && (
          <TestResults
            test={completedTest}
            onRetake={handleRetake}
            onHome={goHome}
          />
        )}

        {view === "history" && (
          <TestHistory
            onViewTest={handleViewTestFromHistory}
            onRetakeTest={handleRetakeFromHistory}
            refreshKey={historyRefresh}
          />
        )}

        {view === "admin-login" && (
          <AdminLogin
            onAuthenticated={handleAdminAuthenticated}
            onCancel={goHome}
          />
        )}

        {view === "spelling-create" && (
          <CreateSpellingTest onTestCreated={handleSpellingTestCreated} />
        )}

        {view === "spelling-test" && currentSpellingTest && (
          <TakeSpellingTest
            test={currentSpellingTest}
            onTestSubmitted={handleSpellingTestSubmitted}
            onCancel={goHome}
          />
        )}

        {view === "spelling-results" && completedSpellingTest && (
          <SpellingResults
            test={completedSpellingTest}
            onRetake={handleSpellingRetake}
            onHome={goHome}
          />
        )}

        {view === "spelling-history" && (
          <SpellingHistory
            onViewTest={handleViewSpellingTestFromHistory}
            onRetakeTest={handleRetakeSpellingFromHistory}
            refreshKey={spellingHistoryRefresh}
          />
        )}

        {view === "allowance" && adminToken && adminUsername && (
          <AllowanceDashboard
            token={adminToken}
            username={adminUsername}
            onLogout={handleAdminLogout}
          />
        )}
      </main>
    </div>
  );
}

export default App;
