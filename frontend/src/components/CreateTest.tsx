/**
 * Form to create a new math test.
 *
 * Collects student name, age, grade level, and number of questions,
 * then calls the backend to generate grade-appropriate problems.
 * On success, passes the created test to the parent via `onTestCreated`.
 */

import { useState } from "react";
import { createTest, type Test, type CreateTestRequest } from "../api";
import { BookOpen, GraduationCap, User, Hash } from "lucide-react";

interface CreateTestProps {
  onTestCreated: (test: Test) => void;
}

export default function CreateTest({ onTestCreated }: CreateTestProps) {
  const [formData, setFormData] = useState<CreateTestRequest>({
    student_name: "",
    age: 8,
    grade_level: 3,
    num_questions: 10,
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const test = await createTest(formData);
      onTestCreated(test);
    } catch {
      setError("Failed to create test. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-lg mx-auto">
      <div className="bg-white rounded-2xl shadow-lg border border-gray-100 overflow-hidden">
        <div className="bg-gradient-to-r from-blue-600 to-indigo-600 px-8 py-6">
          <div className="flex items-center gap-3">
            <BookOpen className="text-white" size={28} />
            <h2 className="text-2xl font-bold text-white">New Math Test</h2>
          </div>
          <p className="text-blue-100 mt-1">
            Generate age-appropriate math problems
          </p>
        </div>

        <form onSubmit={handleSubmit} className="p-8 space-y-6">
          {error && (
            <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg text-sm border border-red-200">
              {error}
            </div>
          )}

          <div>
            <label className="flex items-center gap-2 text-sm font-semibold text-gray-700 mb-2">
              <User size={16} />
              Student Name
            </label>
            <input
              type="text"
              required
              value={formData.student_name}
              onChange={(e) =>
                setFormData({ ...formData, student_name: e.target.value })
              }
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
              placeholder="Enter student name"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="flex items-center gap-2 text-sm font-semibold text-gray-700 mb-2">
                <User size={16} />
                Age
              </label>
              <select
                value={formData.age}
                onChange={(e) =>
                  setFormData({ ...formData, age: Number(e.target.value) })
                }
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
              >
                {Array.from({ length: 15 }, (_, i) => i + 4).map((age) => (
                  <option key={age} value={age}>
                    {age} years old
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="flex items-center gap-2 text-sm font-semibold text-gray-700 mb-2">
                <GraduationCap size={16} />
                Grade Level
              </label>
              <select
                value={formData.grade_level}
                onChange={(e) =>
                  setFormData({
                    ...formData,
                    grade_level: Number(e.target.value),
                  })
                }
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
              >
                {Array.from({ length: 12 }, (_, i) => i + 1).map((grade) => (
                  <option key={grade} value={grade}>
                    Grade {grade}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="flex items-center gap-2 text-sm font-semibold text-gray-700 mb-2">
              <Hash size={16} />
              Number of Questions
            </label>
            <select
              value={formData.num_questions}
              onChange={(e) =>
                setFormData({
                  ...formData,
                  num_questions: Number(e.target.value),
                })
              }
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
            >
              {[5, 10, 15, 20, 25, 30].map((n) => (
                <option key={n} value={n}>
                  {n} questions
                </option>
              ))}
            </select>
          </div>

          <button
            type="submit"
            disabled={loading || !formData.student_name.trim()}
            className="w-full bg-gradient-to-r from-blue-600 to-indigo-600 text-white py-3 px-6 rounded-lg font-semibold hover:from-blue-700 hover:to-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-md hover:shadow-lg"
          >
            {loading ? "Generating..." : "Generate Test"}
          </button>
        </form>
      </div>
    </div>
  );
}
