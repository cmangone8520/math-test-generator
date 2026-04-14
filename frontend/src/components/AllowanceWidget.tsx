/**
 * Student-facing allowance summary widget (public, no auth required).
 *
 * Shows total allowance earned across all math + spelling tests,
 * the last-test earnings, test count, and average percentage.
 * Expandable to reveal a per-test breakdown with Math/Spelling badges.
 * Renders nothing if the student has no completed tests.
 */

import { useState, useEffect } from "react";
import { getStudentAllowance, type StudentAllowance } from "../api";
import { DollarSign, TrendingUp, ChevronDown, ChevronUp } from "lucide-react";

interface AllowanceWidgetProps {
  studentName: string;
}

export default function AllowanceWidget({ studentName }: AllowanceWidgetProps) {
  const [data, setData] = useState<StudentAllowance | null>(null);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getStudentAllowance(studentName)
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch(() => {
        if (!cancelled) setData(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [studentName]);

  if (loading) {
    return (
      <div className="bg-gradient-to-r from-emerald-50 to-teal-50 border border-emerald-200 rounded-xl p-4 animate-pulse">
        <div className="h-5 bg-emerald-200 rounded w-32 mb-2" />
        <div className="h-8 bg-emerald-200 rounded w-20" />
      </div>
    );
  }

  if (!data || data.total_tests === 0) {
    return null;
  }

  const latestTest = data.tests[0];
  const latestAllowance = latestTest ? latestTest.allowance : 0;

  return (
    <div className="bg-gradient-to-r from-emerald-50 to-teal-50 border border-emerald-200 rounded-xl overflow-hidden">
      {/* Summary bar */}
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between px-5 py-4 hover:bg-emerald-100/50 transition-colors"
      >
        <div className="flex items-center gap-3">
          <div className="bg-emerald-500 p-2 rounded-lg">
            <DollarSign className="text-white" size={20} />
          </div>
          <div className="text-left">
            <p className="text-xs font-medium text-emerald-700 uppercase tracking-wide">
              Allowance Earned
            </p>
            <p className="text-2xl font-bold text-emerald-800">
              ${data.total_allowance.toFixed(2)}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <div className="text-right">
            <div className="flex items-center gap-1 text-emerald-600">
              <TrendingUp size={14} />
              <span className="text-sm font-medium">
                +${latestAllowance.toFixed(2)} last test
              </span>
            </div>
            <p className="text-xs text-emerald-600">
              {data.total_tests} test{data.total_tests !== 1 ? "s" : ""} · Avg: {data.average_percentage}%
            </p>
          </div>
          {expanded ? (
            <ChevronUp size={18} className="text-emerald-500" />
          ) : (
            <ChevronDown size={18} className="text-emerald-500" />
          )}
        </div>
      </button>

      {/* Expanded breakdown */}
      {expanded && (
        <div className="border-t border-emerald-200 px-5 py-3 bg-white/50">
          <p className="text-xs font-semibold text-emerald-700 uppercase tracking-wide mb-2">
            Test Breakdown
          </p>
          <div className="space-y-2 max-h-48 overflow-y-auto">
            {data.tests.map((test) => (
              <div
                key={test.test_id}
                className="flex items-center justify-between text-sm py-1.5 border-b border-emerald-100 last:border-0"
              >
                <div className="flex items-center gap-2">
                  <span
                    className={`inline-block w-2 h-2 rounded-full ${
                      test.percentage >= 90
                        ? "bg-green-500"
                        : test.percentage >= 70
                          ? "bg-blue-500"
                          : test.percentage >= 50
                            ? "bg-yellow-500"
                            : "bg-red-500"
                    }`}
                  />
                  <span className={`text-xs font-semibold px-1.5 py-0.5 rounded ${
                    test.test_type === "spelling"
                      ? "bg-amber-100 text-amber-700"
                      : "bg-blue-100 text-blue-700"
                  }`}>
                    {test.test_type === "spelling" ? "Spelling" : "Math"}
                  </span>
                  <span className="text-gray-700">
                    Grade {test.grade_level} · {test.score}/{test.total_questions}
                  </span>
                  <span
                    className={`text-xs font-medium px-1.5 py-0.5 rounded ${
                      test.percentage >= 90
                        ? "bg-green-100 text-green-700"
                        : test.percentage >= 70
                          ? "bg-blue-100 text-blue-700"
                          : test.percentage >= 50
                            ? "bg-yellow-100 text-yellow-700"
                            : "bg-red-100 text-red-700"
                    }`}
                  >
                    {test.percentage}%
                  </span>
                </div>
                <span className="font-semibold text-emerald-700">
                  ${test.allowance.toFixed(2)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
