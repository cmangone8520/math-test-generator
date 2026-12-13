/**
 * Admin-only allowance dashboard.
 *
 * Two tabs:
 * - **Allowance Overview** — grand total, per-student summaries with
 *   expandable per-test breakdowns showing Math / Spelling badges.
 * - **Weekly Bills** — delegates to {@link AllowanceBilling} for bill
 *   management (pay, undo, adjust, transaction history).
 *
 * Requires a valid admin JWT token passed as a prop.
 */

import { useState, useEffect, useCallback } from "react";
import { getAllowance, type AllowanceSummary, type StudentAllowance } from "../api";
import { DollarSign, Search, ChevronDown, ChevronUp, LogOut, TrendingUp, Receipt } from "lucide-react";
import AllowanceBilling from "./AllowanceBilling";

interface AllowanceDashboardProps {
  token: string;
  username: string;
  onLogout: () => void;
}

export default function AllowanceDashboard({ token, username, onLogout }: AllowanceDashboardProps) {
  const [data, setData] = useState<AllowanceSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [searchName, setSearchName] = useState("");
  const [expandedStudent, setExpandedStudent] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"overview" | "bills">("overview");

  const loadAllowance = useCallback(async (name?: string) => {
    setLoading(true);
    setError("");
    try {
      const result = await getAllowance(token, name);
      setData(result);
    } catch {
      setError("Failed to load allowance data");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    loadAllowance();
  }, [loadAllowance]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadAllowance(searchName || undefined);
  };

  const toggleStudent = (name: string) => {
    setExpandedStudent(expandedStudent === name ? null : name);
  };

  const formatCurrency = (amount: number) => {
    return `$${amount.toFixed(2)}`;
  };

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  const getScoreColor = (percentage: number) => {
    if (percentage >= 90) return "text-green-700 bg-green-100";
    if (percentage >= 70) return "text-blue-700 bg-blue-100";
    if (percentage >= 50) return "text-yellow-700 bg-yellow-100";
    return "text-red-700 bg-red-100";
  };

  return (
    <div className="max-w-4xl mx-auto">
      <div className="bg-white rounded-2xl shadow-lg border border-gray-100 overflow-hidden">
        {/* Header */}
        <div className="bg-gradient-to-r from-amber-600 to-orange-600 px-8 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <DollarSign className="text-white" size={28} />
              <div>
                <h2 className="text-2xl font-bold text-white">Allowance Dashboard</h2>
                <p className="text-amber-100 mt-1">
                  Logged in as <span className="font-semibold">{username}</span>
                </p>
              </div>
            </div>
            <button
              onClick={onLogout}
              className="flex items-center gap-2 px-4 py-2 bg-white/20 text-white rounded-lg hover:bg-white/30 transition-colors text-sm font-medium"
            >
              <LogOut size={16} />
              Logout
            </button>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-gray-200 px-8 pt-4">
          <button
            onClick={() => setActiveTab("overview")}
            className={`flex items-center gap-2 px-4 py-3 text-sm font-semibold border-b-2 transition-colors ${
              activeTab === "overview"
                ? "border-amber-600 text-amber-700"
                : "border-transparent text-gray-500 hover:text-gray-700"
            }`}
          >
            <DollarSign size={16} />
            Allowance Overview
          </button>
          <button
            onClick={() => setActiveTab("bills")}
            className={`flex items-center gap-2 px-4 py-3 text-sm font-semibold border-b-2 transition-colors ${
              activeTab === "bills"
                ? "border-amber-600 text-amber-700"
                : "border-transparent text-gray-500 hover:text-gray-700"
            }`}
          >
            <Receipt size={16} />
            Weekly Bills
          </button>
        </div>

        {activeTab === "bills" ? (
          <div className="p-8">
            <AllowanceBilling token={token} />
          </div>
        ) : (
        <>
        {/* Grand total cards */}
        {data && (
          <div className="grid grid-cols-2 gap-4 px-8 pt-6">
            <div className="bg-gradient-to-br from-green-50 to-emerald-50 border border-green-200 rounded-xl p-5">
              <div className="flex items-center gap-2 text-green-600 mb-1">
                <DollarSign size={18} />
                <span className="text-sm font-semibold">Total Allowance</span>
              </div>
              <div className="text-3xl font-bold text-green-700">
                {formatCurrency(data.total_allowance)}
              </div>
            </div>
            <div className="bg-gradient-to-br from-blue-50 to-indigo-50 border border-blue-200 rounded-xl p-5">
              <div className="flex items-center gap-2 text-blue-600 mb-1">
                <TrendingUp size={18} />
                <span className="text-sm font-semibold">Completed Tests</span>
              </div>
              <div className="text-3xl font-bold text-blue-700">
                {data.total_tests}
              </div>
            </div>
          </div>
        )}

        {/* Search */}
        <div className="px-8 pt-6">
          <form onSubmit={handleSearch} className="flex gap-3">
            <div className="flex-1 relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={18} />
              <input
                type="text"
                value={searchName}
                onChange={(e) => setSearchName(e.target.value)}
                placeholder="Search by student name..."
                className="w-full pl-10 pr-4 py-2.5 border border-gray-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors"
              />
            </div>
            <button
              type="submit"
              className="px-5 py-2.5 bg-amber-600 text-white rounded-lg hover:bg-amber-700 transition-colors font-medium"
            >
              Search
            </button>
          </form>
        </div>

        {/* Student list */}
        <div className="p-8">
          {loading ? (
            <div className="text-center py-12 text-gray-500">Loading...</div>
          ) : error ? (
            <div className="text-center py-12 text-red-500">{error}</div>
          ) : !data || data.students.length === 0 ? (
            <div className="text-center py-12">
              <DollarSign className="mx-auto mb-3 text-gray-300" size={48} />
              <p className="text-gray-500 text-lg">No completed tests found</p>
              <p className="text-gray-400 text-sm mt-1">
                Students need to complete tests to earn allowance
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {data.students.map((student: StudentAllowance) => (
                <div key={student.student_name} className="border border-gray-200 rounded-xl overflow-hidden hover:border-gray-300 transition-colors">
                  {/* Student summary row */}
                  <div
                    className="flex items-center justify-between p-4 cursor-pointer hover:bg-gray-50"
                    onClick={() => toggleStudent(student.student_name)}
                  >
                    <div className="flex items-center gap-4">
                      <div className="w-12 h-12 rounded-xl bg-amber-100 flex items-center justify-center">
                        <DollarSign className="text-amber-700" size={22} />
                      </div>
                      <div>
                        <div className="font-semibold text-gray-800">{student.student_name}</div>
                        <div className="text-sm text-gray-500">
                          {student.total_tests} test{student.total_tests !== 1 ? "s" : ""} · Avg: {student.average_percentage}%
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <div className="text-right">
                        <div className="text-lg font-bold text-green-700">
                          {formatCurrency(student.total_allowance)}
                        </div>
                        <div className="text-xs text-gray-500">earned</div>
                      </div>
                      {expandedStudent === student.student_name ? (
                        <ChevronUp size={18} className="text-gray-400" />
                      ) : (
                        <ChevronDown size={18} className="text-gray-400" />
                      )}
                    </div>
                  </div>

                  {/* Expanded test details */}
                  {expandedStudent === student.student_name && (
                    <div className="border-t border-gray-200 bg-gray-50 p-4">
                      <div className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">
                        Test Breakdown
                      </div>
                      <div className="space-y-2">
                        {student.tests.map((test) => (
                          <div
                            key={test.test_id}
                            className="flex items-center justify-between p-3 bg-white rounded-lg border border-gray-200"
                          >
                            <div className="flex items-center gap-3">
                              <div className={`px-2.5 py-1 rounded-full text-xs font-bold ${getScoreColor(test.percentage)}`}>
                                {test.percentage}%
                              </div>
                              <div className="text-sm">
                                <span className={`text-xs font-semibold px-1.5 py-0.5 rounded mr-1.5 ${
                                  test.test_type === "spelling"
                                    ? "bg-amber-100 text-amber-700"
                                    : "bg-blue-100 text-blue-700"
                                }`}>
                                  {test.test_type === "spelling" ? "Spelling" : "Math"}
                                </span>
                                <span className="text-gray-700">
                                  Grade {test.grade_level} · {test.score}/{test.total_questions} correct
                                </span>
                                <span className="text-gray-400 ml-2">
                                  {formatDate(test.created_at)}
                                </span>
                              </div>
                            </div>
                            <div className="font-bold text-green-700 text-sm">
                              {formatCurrency(test.allowance)}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
        </>
        )}
      </div>
    </div>
  );
}
