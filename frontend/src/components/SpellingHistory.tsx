/**
 * Spelling test history list with search, expand, retake, and delete.
 *
 * Fetches all past spelling tests (optionally filtered by student name).
 * Each row is expandable to show per-word details with correct/incorrect
 * feedback.  Actions: View Results, Retake, Delete.
 */

import { useState, useEffect } from "react";
import { getSpellingTests, getSpellingTest, retakeSpellingTest, deleteSpellingTest, type SpellingTestSummary, type SpellingTest } from "../api";
import { History, RotateCcw, Eye, Trash2, Search, ChevronDown, ChevronUp } from "lucide-react";

interface SpellingHistoryProps {
  onViewTest: (test: SpellingTest) => void;
  onRetakeTest: (test: SpellingTest) => void;
  refreshKey: number;
}

export default function SpellingHistory({ onViewTest, onRetakeTest, refreshKey }: SpellingHistoryProps) {
  const [tests, setTests] = useState<SpellingTestSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchName, setSearchName] = useState("");
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [expandedTest, setExpandedTest] = useState<SpellingTest | null>(null);

  useEffect(() => {
    loadTests();
  }, [refreshKey]);

  const loadTests = async (name?: string) => {
    setLoading(true);
    try {
      const data = await getSpellingTests(name);
      setTests(data);
    } catch {
      console.error("Failed to load spelling tests");
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadTests(searchName || undefined);
  };

  const handleExpand = async (testId: number) => {
    if (expandedId === testId) {
      setExpandedId(null);
      setExpandedTest(null);
      return;
    }
    try {
      const test = await getSpellingTest(testId);
      setExpandedId(testId);
      setExpandedTest(test);
    } catch {
      console.error("Failed to load spelling test details");
    }
  };

  const handleRetake = async (testId: number) => {
    try {
      const newTest = await retakeSpellingTest(testId);
      onRetakeTest(newTest);
    } catch {
      console.error("Failed to retake spelling test");
    }
  };

  const handleDelete = async (testId: number) => {
    if (!confirm("Are you sure you want to delete this spelling test?")) return;
    try {
      await deleteSpellingTest(testId);
      setTests(tests.filter((t) => t.id !== testId));
    } catch {
      console.error("Failed to delete spelling test");
    }
  };

  const getScoreColor = (percentage: number) => {
    if (percentage >= 90) return "text-green-700 bg-green-100";
    if (percentage >= 70) return "text-blue-700 bg-blue-100";
    if (percentage >= 50) return "text-yellow-700 bg-yellow-100";
    return "text-red-700 bg-red-100";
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

  return (
    <div className="max-w-3xl mx-auto">
      <div className="bg-white rounded-2xl shadow-lg border border-gray-100 overflow-hidden">
        <div className="bg-gradient-to-r from-amber-500 to-orange-500 px-8 py-6">
          <div className="flex items-center gap-3">
            <History className="text-white" size={28} />
            <h2 className="text-2xl font-bold text-white">Spelling Test History</h2>
          </div>
          <p className="text-amber-100 mt-1">
            View past spelling tests and track progress
          </p>
        </div>

        {/* Search bar */}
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
              className="px-5 py-2.5 bg-amber-500 text-white rounded-lg hover:bg-amber-600 transition-colors font-medium"
            >
              Search
            </button>
          </form>
        </div>

        {/* Tests list */}
        <div className="p-8">
          {loading ? (
            <div className="text-center py-12 text-gray-500">Loading...</div>
          ) : tests.length === 0 ? (
            <div className="text-center py-12">
              <History className="mx-auto mb-3 text-gray-300" size={48} />
              <p className="text-gray-500 text-lg">No spelling tests found</p>
              <p className="text-gray-400 text-sm mt-1">
                Create a new spelling test to get started
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {tests.map((test) => (
                <div key={test.id} className="border border-gray-200 rounded-xl overflow-hidden hover:border-gray-300 transition-colors">
                  <div
                    className="flex items-center justify-between p-4 cursor-pointer hover:bg-gray-50"
                    onClick={() => handleExpand(test.id)}
                  >
                    <div className="flex items-center gap-4">
                      <div
                        className={`w-12 h-12 rounded-xl flex items-center justify-center font-bold text-sm ${
                          test.completed
                            ? getScoreColor(test.percentage)
                            : "bg-gray-100 text-gray-500"
                        }`}
                      >
                        {test.completed
                          ? `${Math.round(test.percentage)}%`
                          : "—"}
                      </div>
                      <div>
                        <div className="font-semibold text-gray-800">
                          {test.student_name}
                        </div>
                        <div className="text-sm text-gray-500">
                          Grade {test.grade_level} · {test.num_words} words · {formatDate(test.created_at)}
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {test.completed && (
                        <span className="text-sm font-medium text-gray-600">
                          {test.score}/{test.total_words}
                        </span>
                      )}
                      {!test.completed && (
                        <span className="text-xs font-medium px-3 py-1 bg-amber-100 text-amber-700 rounded-full">
                          In Progress
                        </span>
                      )}
                      {expandedId === test.id ? (
                        <ChevronUp size={18} className="text-gray-400" />
                      ) : (
                        <ChevronDown size={18} className="text-gray-400" />
                      )}
                    </div>
                  </div>

                  {/* Expanded details */}
                  {expandedId === test.id && expandedTest && (
                    <div className="border-t border-gray-200 bg-gray-50 p-4">
                      <div className="space-y-2 mb-4">
                        {expandedTest.words.map((w, idx) => (
                          <div
                            key={w.id}
                            className={`flex items-center justify-between p-3 rounded-lg text-sm ${
                              w.is_correct === null
                                ? "bg-white border border-gray-200"
                                : w.is_correct
                                ? "bg-green-50 border border-green-200"
                                : "bg-red-50 border border-red-200"
                            }`}
                          >
                            <span className="text-gray-700">
                              <span className="text-gray-400 mr-2">{idx + 1}.</span>
                              {w.hint && <span className="italic text-gray-500">{w.hint}</span>}
                            </span>
                            <span className="font-medium ml-4 flex-shrink-0">
                              {w.student_answer !== null ? (
                                <>
                                  <span className={w.is_correct ? "text-green-700" : "text-red-700"}>
                                    {w.student_answer}
                                  </span>
                                  {!w.is_correct && (
                                    <span className="text-gray-500 ml-1">
                                      (correct: {w.word})
                                    </span>
                                  )}
                                </>
                              ) : (
                                <span className="text-gray-400">Not answered</span>
                              )}
                            </span>
                          </div>
                        ))}
                      </div>

                      <div className="flex gap-2">
                        {test.completed && (
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              onViewTest(expandedTest);
                            }}
                            className="flex items-center gap-1.5 px-4 py-2 text-sm bg-amber-500 text-white rounded-lg hover:bg-amber-600 transition-colors"
                          >
                            <Eye size={14} />
                            View Results
                          </button>
                        )}
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleRetake(test.id);
                          }}
                          className="flex items-center gap-1.5 px-4 py-2 text-sm bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                        >
                          <RotateCcw size={14} />
                          Retake
                        </button>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDelete(test.id);
                          }}
                          className="flex items-center gap-1.5 px-4 py-2 text-sm bg-red-100 text-red-700 rounded-lg hover:bg-red-200 transition-colors ml-auto"
                        >
                          <Trash2 size={14} />
                          Delete
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
