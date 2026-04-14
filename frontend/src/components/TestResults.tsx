/**
 * Graded math test results view.
 *
 * Shows the overall score with a color-coded header, an AllowanceWidget
 * for the student, and a per-question review with correct/incorrect
 * feedback (including equation feedback for word problems).
 */

import { type Test } from "../api";
import { Trophy, CheckCircle, XCircle, RotateCcw, Home } from "lucide-react";
import AllowanceWidget from "./AllowanceWidget";

interface TestResultsProps {
  test: Test;
  onRetake: () => void;
  onHome: () => void;
}

export default function TestResults({ test, onRetake, onHome }: TestResultsProps) {
  const percentage = Math.round((test.score / test.total_questions) * 100);

  const getGradeColor = () => {
    if (percentage >= 90) return "from-green-500 to-emerald-500";
    if (percentage >= 70) return "from-blue-500 to-cyan-500";
    if (percentage >= 50) return "from-yellow-500 to-orange-500";
    return "from-red-500 to-pink-500";
  };

  const getGradeEmoji = () => {
    if (percentage >= 90) return "🌟";
    if (percentage >= 70) return "👍";
    if (percentage >= 50) return "💪";
    return "📚";
  };

  const getGradeMessage = () => {
    if (percentage >= 90) return "Excellent work!";
    if (percentage >= 70) return "Good job!";
    if (percentage >= 50) return "Keep practicing!";
    return "Let's try again!";
  };

  return (
    <div className="max-w-2xl mx-auto">
      <div className="bg-white rounded-2xl shadow-lg border border-gray-100 overflow-hidden">
        {/* Score header */}
        <div className={`bg-gradient-to-r ${getGradeColor()} px-8 py-8 text-center`}>
          <div className="flex items-center justify-center gap-3 mb-2">
            <Trophy className="text-white" size={32} />
            <h2 className="text-3xl font-bold text-white">Test Complete!</h2>
          </div>
          <div className="text-6xl font-bold text-white my-4">
            {percentage}%
          </div>
          <div className="text-white text-xl">
            {test.score} / {test.total_questions} correct {getGradeEmoji()}
          </div>
          <p className="text-white/80 mt-2 text-lg">{getGradeMessage()}</p>
        </div>

        {/* Allowance widget */}
        <div className="px-8 pt-6">
          <AllowanceWidget studentName={test.student_name} />
        </div>

        {/* Questions review */}
        <div className="p-8">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">
            Review Answers
          </h3>

          <div className="space-y-3">
            {test.questions.map((q, idx) => (
              <div
                key={q.id}
                className={`flex items-center justify-between p-4 rounded-xl border-2 ${
                  q.is_correct
                    ? "bg-green-50 border-green-200"
                    : "bg-red-50 border-red-200"
                }`}
              >
                <div className="flex items-center gap-3">
                  {q.is_correct ? (
                    <CheckCircle className="text-green-600 flex-shrink-0" size={22} />
                  ) : (
                    <XCircle className="text-red-600 flex-shrink-0" size={22} />
                  )}
                  <div>
                    <span className="text-sm text-gray-500 mr-2">Q{idx + 1}.</span>
                    <span className="font-medium text-gray-800">
                      {q.question_text}
                    </span>
                  </div>
                </div>
                <div className="text-right flex-shrink-0 ml-4">
                  {/* Equation feedback for word problems */}
                  {q.operation === "word_problem" && q.correct_equation && (
                    <div className={`text-sm font-medium mb-1 ${q.equation_correct ? "text-green-600" : "text-red-600"}`}>
                      Equation: {q.student_equation || "(not answered)"}
                      {!q.equation_correct && (
                        <span className="text-gray-500 ml-1">→ {q.correct_equation}</span>
                      )}
                    </div>
                  )}
                  <div className={`font-bold ${q.is_correct ? "text-green-700" : "text-red-700"}`}>
                    Your answer: {q.student_answer}
                  </div>
                  {!q.is_correct && (
                    <div className="text-sm text-gray-600">
                      Correct: {q.correct_answer}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* Action buttons */}
          <div className="flex gap-4 mt-8">
            <button
              onClick={onRetake}
              className="flex-1 flex items-center justify-center gap-2 px-6 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-lg font-semibold hover:from-blue-700 hover:to-indigo-700 transition-all shadow-md"
            >
              <RotateCcw size={18} />
              Retake Test
            </button>
            <button
              onClick={onHome}
              className="flex-1 flex items-center justify-center gap-2 px-6 py-3 bg-gray-100 text-gray-700 rounded-lg font-semibold hover:bg-gray-200 transition-colors"
            >
              <Home size={18} />
              Back to Home
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
