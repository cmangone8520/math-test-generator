/**
 * Form to create a new spelling test.
 *
 * Collects student name, age, grade level, and number of words,
 * then calls the backend to generate grade-appropriate spelling words.
 * On success, passes the created test to the parent via `onTestCreated`.
 */

import { useState } from "react";
import { createSpellingTest, type SpellingTest, type CreateSpellingTestRequest } from "../api";
import { BookOpen, GraduationCap, User, Hash } from "lucide-react";

interface CreateSpellingTestProps {
  onTestCreated: (test: SpellingTest) => void;
}

export default function CreateSpellingTest({ onTestCreated }: CreateSpellingTestProps) {
  const [formData, setFormData] = useState<CreateSpellingTestRequest>({
    student_name: "",
    age: 8,
    grade_level: 3,
    num_words: 10,
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");

    try {
      const test = await createSpellingTest(formData);
      onTestCreated(test);
    } catch {
      setError("Failed to create spelling test. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-lg mx-auto">
      <div className="bg-white rounded-2xl shadow-lg border border-gray-100 overflow-hidden">
        <div className="bg-gradient-to-r from-amber-500 to-orange-500 px-8 py-6">
          <div className="flex items-center gap-3">
            <BookOpen className="text-white" size={28} />
            <h2 className="text-2xl font-bold text-white">New Spelling Test</h2>
          </div>
          <p className="text-amber-100 mt-1">
            Generate age-appropriate spelling words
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
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors"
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
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors"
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
                className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors"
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
              Number of Words
            </label>
            <select
              value={formData.num_words}
              onChange={(e) =>
                setFormData({
                  ...formData,
                  num_words: Number(e.target.value),
                })
              }
              className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors"
            >
              {[5, 10, 15, 20, 25, 30].map((n) => (
                <option key={n} value={n}>
                  {n} words
                </option>
              ))}
            </select>
          </div>

          <button
            type="submit"
            disabled={loading || !formData.student_name.trim()}
            className="w-full bg-gradient-to-r from-amber-500 to-orange-500 text-white py-3 px-6 rounded-lg font-semibold hover:from-amber-600 hover:to-orange-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-md hover:shadow-lg"
          >
            {loading ? "Generating..." : "Generate Spelling Test"}
          </button>
        </form>
      </div>
    </div>
  );
}
