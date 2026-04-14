/**
 * Interactive math test-taking interface.
 *
 * Displays one question at a time with navigation dots, a progress bar,
 * and operation-specific UI (algebra "x =" prefix, word-problem equation
 * input).  On submit, answers are sent to the backend for grading.
 */

import { useState } from "react";
import { submitTest, type Test } from "../api";
import { ClipboardCheck, ArrowRight, ArrowLeft, Send } from "lucide-react";

interface TakeTestProps {
  test: Test;
  onTestSubmitted: (result: Test) => void;
  onCancel: () => void;
}

export default function TakeTest({ test, onTestSubmitted, onCancel }: TakeTestProps) {
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [equations, setEquations] = useState<Record<number, string>>({});
  const [currentQuestion, setCurrentQuestion] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const question = test.questions[currentQuestion];
  const totalQuestions = test.questions.length;
  const answeredCount = Object.keys(answers).filter((k) => answers[Number(k)] !== "").length;
  // For word problems with equations, both equation and answer must be filled
  const allAnswered = test.questions.every((q) => {
    const hasAnswer = answers[q.id] !== undefined && answers[q.id] !== "";
    if (q.operation === "word_problem" && q.correct_equation) {
      const hasEquation = equations[q.id] !== undefined && equations[q.id] !== "";
      return hasAnswer && hasEquation;
    }
    return hasAnswer;
  });

  const handleAnswerChange = (questionId: number, value: string) => {
    setAnswers({ ...answers, [questionId]: value });
  };

  const handleEquationChange = (questionId: number, value: string) => {
    setEquations({ ...equations, [questionId]: value });
  };

  const handleSubmit = async () => {
    if (!allAnswered) return;
    setLoading(true);
    setError("");

    try {
      const formattedAnswers = test.questions.map((q) => ({
        question_id: q.id,
        student_answer: parseFloat(answers[q.id]),
        ...(q.operation === "word_problem" && q.correct_equation && equations[q.id]
          ? { student_equation: equations[q.id] }
          : {}),
      }));
      const result = await submitTest(test.id, formattedAnswers);
      onTestSubmitted(result);
    } catch {
      setError("Failed to submit test. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const getOperationColor = (op: string) => {
    switch (op) {
      case "addition": return "bg-green-100 text-green-700";
      case "subtraction": return "bg-orange-100 text-orange-700";
      case "multiplication": return "bg-purple-100 text-purple-700";
      case "division": return "bg-blue-100 text-blue-700";
      case "algebra": return "bg-pink-100 text-pink-700";
      case "word_problem": return "bg-teal-100 text-teal-700";
      default: return "bg-gray-100 text-gray-700";
    }
  };

  return (
    <div className="max-w-2xl mx-auto">
      <div className="bg-white rounded-2xl shadow-lg border border-gray-100 overflow-hidden">
        <div className="bg-gradient-to-r from-emerald-600 to-teal-600 px-8 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <ClipboardCheck className="text-white" size={28} />
              <div>
                <h2 className="text-2xl font-bold text-white">Math Test</h2>
                <p className="text-emerald-100">
                  {test.student_name} · Grade {test.grade_level}
                </p>
              </div>
            </div>
            <div className="text-right">
              <div className="text-white font-bold text-lg">
                {answeredCount}/{totalQuestions}
              </div>
              <div className="text-emerald-100 text-sm">answered</div>
            </div>
          </div>

          {/* Progress bar */}
          <div className="mt-4 bg-emerald-800 rounded-full h-2">
            <div
              className="bg-white rounded-full h-2 transition-all duration-300"
              style={{ width: `${(answeredCount / totalQuestions) * 100}%` }}
            />
          </div>
        </div>

        <div className="p-8">
          {error && (
            <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg text-sm mb-6 border border-red-200">
              {error}
            </div>
          )}

          {/* Question navigation dots */}
          <div className="flex flex-wrap gap-2 mb-8 justify-center">
            {test.questions.map((q, idx) => (
              <button
                key={q.id}
                onClick={() => setCurrentQuestion(idx)}
                className={`w-9 h-9 rounded-full text-sm font-semibold transition-all ${
                  idx === currentQuestion
                    ? "bg-emerald-600 text-white shadow-md scale-110"
                    : answers[q.id] !== undefined && answers[q.id] !== ""
                    ? "bg-emerald-100 text-emerald-700 hover:bg-emerald-200"
                    : "bg-gray-100 text-gray-500 hover:bg-gray-200"
                }`}
              >
                {idx + 1}
              </button>
            ))}
          </div>

          {/* Current question */}
          <div className="bg-gray-50 rounded-xl p-8 mb-6">
            <div className="flex items-center justify-between mb-4">
              <span className="text-sm font-medium text-gray-500">
                Question {currentQuestion + 1} of {totalQuestions}
              </span>
              <span className={`text-xs font-semibold px-3 py-1 rounded-full ${getOperationColor(question.operation)}`}>
                {question.operation === "word_problem" ? "word problem" : question.operation}
              </span>
            </div>

            {question.operation === "algebra" && (
              <div className="text-sm font-medium text-pink-600 text-center mb-2">
                Solve for x:
              </div>
            )}
            {question.operation === "word_problem" && (
              <div className="text-sm font-medium text-teal-600 text-center mb-2">
                Read carefully:
              </div>
            )}
            <div className={`font-bold text-gray-800 text-center mb-8 py-4 ${
              question.operation === "word_problem" ? "text-lg leading-relaxed" : "text-4xl"
            }`}>
              {question.question_text}
            </div>

            {/* Equation input for word problems */}
            {question.operation === "word_problem" && question.correct_equation && (
              <div className="mb-6">
                <label className="block text-sm font-medium text-teal-700 text-center mb-2">
                  Write the equation:
                </label>
                <div className="flex justify-center">
                  <input
                    type="text"
                    value={equations[question.id] ?? ""}
                    onChange={(e) => handleEquationChange(question.id, e.target.value)}
                    className="w-64 text-center text-xl font-bold px-4 py-3 border-2 border-teal-300 rounded-xl focus:ring-2 focus:ring-teal-500 focus:border-teal-500 transition-colors bg-teal-50"
                    placeholder="e.g. 3 + 5"
                    autoFocus
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        // Move focus to the answer input
                        const answerInput = document.getElementById("answer-input");
                        if (answerInput) answerInput.focus();
                      }
                    }}
                  />
                </div>
              </div>
            )}

            {/* Answer input */}
            <div className="flex justify-center">
              {question.operation === "algebra" && (
                <span className="text-2xl font-bold text-gray-500 mr-2 self-center">x =</span>
              )}
              {question.operation === "word_problem" && question.correct_equation && (
                <span className="text-sm font-medium text-gray-500 mr-2 self-center">Answer =</span>
              )}
              <input
                id="answer-input"
                type="number"
                step="any"
                value={answers[question.id] ?? ""}
                onChange={(e) => handleAnswerChange(question.id, e.target.value)}
                className="w-48 text-center text-2xl font-bold px-4 py-3 border-2 border-gray-300 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 transition-colors"
                placeholder="?"
                autoFocus={!(question.operation === "word_problem" && question.correct_equation)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    if (currentQuestion < totalQuestions - 1) {
                      setCurrentQuestion(currentQuestion + 1);
                    }
                  }
                }}
              />
            </div>
          </div>

          {/* Navigation buttons */}
          <div className="flex items-center justify-between">
            <button
              onClick={() => currentQuestion > 0 ? setCurrentQuestion(currentQuestion - 1) : onCancel()}
              className="flex items-center gap-2 px-5 py-2.5 text-gray-600 hover:text-gray-800 hover:bg-gray-100 rounded-lg transition-colors"
            >
              <ArrowLeft size={18} />
              {currentQuestion > 0 ? "Previous" : "Cancel"}
            </button>

            {currentQuestion < totalQuestions - 1 ? (
              <button
                onClick={() => setCurrentQuestion(currentQuestion + 1)}
                className="flex items-center gap-2 px-5 py-2.5 bg-emerald-600 text-white rounded-lg hover:bg-emerald-700 transition-colors"
              >
                Next
                <ArrowRight size={18} />
              </button>
            ) : (
              <button
                onClick={handleSubmit}
                disabled={!allAnswered || loading}
                className="flex items-center gap-2 px-6 py-2.5 bg-gradient-to-r from-emerald-600 to-teal-600 text-white rounded-lg hover:from-emerald-700 hover:to-teal-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-md"
              >
                <Send size={18} />
                {loading ? "Submitting..." : "Submit Test"}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
