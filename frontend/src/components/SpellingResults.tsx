/**
 * Graded spelling test results view.
 *
 * Shows the overall score with a color-coded header, an AllowanceWidget
 * for the student, and a per-word review with correct/incorrect feedback
 * including the correct spelling for missed words.
 */

import { type SpellingTest } from "../api";
import { Trophy, CheckCircle, XCircle, RotateCcw, Home } from "lucide-react";
import AllowanceWidget from "./AllowanceWidget";

interface SpellingResultsProps {
  test: SpellingTest;
  onRetake: () => void;
  onHome: () => void;
}

export default function SpellingResults({ test, onRetake, onHome }: SpellingResultsProps) {
  const percentage = Math.round((test.score / test.total_words) * 100);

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
    if (percentage >= 90) return "Excellent spelling!";
    if (percentage >= 70) return "Good job!";
    if (percentage >= 50) return "Keep practicing!";
    return "Let's try again!";
  };

  const getDifficultyColor = (difficulty: string) => {
    switch (difficulty) {
      case "easy": return "bg-green-100 text-green-700";
      case "medium": return "bg-yellow-100 text-yellow-700";
      case "hard": return "bg-red-100 text-red-700";
      default: return "bg-gray-100 text-gray-700";
    }
  };

  return (
    <div className="max-w-2xl mx-auto">
      <div className="bg-white rounded-2xl shadow-lg border border-gray-100 overflow-hidden">
        {/* Score header */}
        <div className={`bg-gradient-to-r ${getGradeColor()} px-8 py-8 text-center`}>
          <div className="flex items-center justify-center gap-3 mb-2">
            <Trophy className="text-white" size={32} />
            <h2 className="text-3xl font-bold text-white">Spelling Test Complete!</h2>
          </div>
          <div className="text-6xl font-bold text-white my-4">
            {percentage}%
          </div>
          <div className="text-white text-xl">
            {test.score} / {test.total_words} correct {getGradeEmoji()}
          </div>
          <p className="text-white/80 mt-2 text-lg">{getGradeMessage()}</p>
        </div>

        {/* Allowance widget */}
        <div className="px-8 pt-6">
          <AllowanceWidget studentName={test.student_name} />
        </div>

        {/* Words review */}
        <div className="p-8">
          <h3 className="text-lg font-semibold text-gray-800 mb-4">
            Review Answers
          </h3>

          <div className="space-y-3">
            {test.words.map((w, idx) => (
              <div
                key={w.id}
                className={`flex items-center justify-between p-4 rounded-xl border-2 ${
                  w.is_correct
                    ? "bg-green-50 border-green-200"
                    : "bg-red-50 border-red-200"
                }`}
              >
                <div className="flex items-center gap-3">
                  {w.is_correct ? (
                    <CheckCircle className="text-green-600 flex-shrink-0" size={22} />
                  ) : (
                    <XCircle className="text-red-600 flex-shrink-0" size={22} />
                  )}
                  <div>
                    <span className="text-sm text-gray-500 mr-2">#{idx + 1}</span>
                    <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${getDifficultyColor(w.difficulty)}`}>
                      {w.difficulty}
                    </span>
                    {w.hint && (
                      <p className="text-sm text-gray-500 italic mt-1">{w.hint}</p>
                    )}
                  </div>
                </div>
                <div className="text-right flex-shrink-0 ml-4">
                  <div className={`font-bold tracking-wider ${w.is_correct ? "text-green-700" : "text-red-700"}`}>
                    {w.student_answer || "(blank)"}
                  </div>
                  {!w.is_correct && (
                    <div className="text-sm text-gray-600 font-medium">
                      Correct: <span className="tracking-wider">{w.word}</span>
                    </div>
                  )}
                  {w.is_correct && (
                    <div className="text-sm text-green-600 font-medium tracking-wider">
                      {w.word}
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
              className="flex-1 flex items-center justify-center gap-2 px-6 py-3 bg-gradient-to-r from-amber-500 to-orange-500 text-white rounded-lg font-semibold hover:from-amber-600 hover:to-orange-600 transition-all shadow-md"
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
