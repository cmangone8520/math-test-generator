/**
 * Interactive spelling test-taking interface.
 *
 * Displays one word at a time with a "Play Word" button that streams
 * OpenAI TTS audio, an optional hint toggle, and a text input for the
 * student's spelling attempt.  Disables browser spellcheck / autocorrect.
 */

import { useState, useRef, useCallback } from "react";
import { submitSpellingTest, getSpellingTtsUrl, type SpellingTest } from "../api";
import { ClipboardCheck, ArrowRight, ArrowLeft, Send, Volume2, Lightbulb } from "lucide-react";

interface TakeSpellingTestProps {
  test: SpellingTest;
  onTestSubmitted: (result: SpellingTest) => void;
  onCancel: () => void;
}

export default function TakeSpellingTest({ test, onTestSubmitted, onCancel }: TakeSpellingTestProps) {
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [currentWord, setCurrentWord] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showHint, setShowHint] = useState(false);
  const [audioLoading, setAudioLoading] = useState(false);
  const [audioError, setAudioError] = useState("");
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const word = test.words[currentWord];
  const totalWords = test.words.length;
  const answeredCount = Object.keys(answers).filter((k) => answers[Number(k)] !== "").length;
  const allAnswered = test.words.every(
    (w) => answers[w.id] !== undefined && answers[w.id] !== ""
  );

  const handleAnswerChange = (wordId: number, value: string) => {
    setAnswers({ ...answers, [wordId]: value });
  };

  const playAudio = useCallback(async () => {
    setAudioLoading(true);
    setAudioError("");

    try {
      // Stop any currently playing audio
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }

      const url = getSpellingTtsUrl(word.word);
      const audio = new Audio(url);
      audioRef.current = audio;

      audio.oncanplaythrough = () => {
        setAudioLoading(false);
        audio.play().catch(() => {
          setAudioError("Could not play audio");
          setAudioLoading(false);
        });
      };

      audio.onerror = () => {
        setAudioError("Audio not available. Check OpenAI API key.");
        setAudioLoading(false);
      };

      audio.load();
    } catch {
      setAudioError("Failed to load audio");
      setAudioLoading(false);
    }
  }, [word.word]);

  const handleSubmit = async () => {
    if (!allAnswered) return;
    setLoading(true);
    setError("");

    try {
      const formattedAnswers = test.words.map((w) => ({
        word_id: w.id,
        student_answer: answers[w.id],
      }));
      const result = await submitSpellingTest(test.id, formattedAnswers);
      onTestSubmitted(result);
    } catch {
      setError("Failed to submit test. Please try again.");
    } finally {
      setLoading(false);
    }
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
        <div className="bg-gradient-to-r from-amber-500 to-orange-500 px-8 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <ClipboardCheck className="text-white" size={28} />
              <div>
                <h2 className="text-2xl font-bold text-white">Spelling Test</h2>
                <p className="text-amber-100">
                  {test.student_name} · Grade {test.grade_level}
                </p>
              </div>
            </div>
            <div className="text-right">
              <div className="text-white font-bold text-lg">
                {answeredCount}/{totalWords}
              </div>
              <div className="text-amber-100 text-sm">answered</div>
            </div>
          </div>

          {/* Progress bar */}
          <div className="mt-4 bg-amber-700 rounded-full h-2">
            <div
              className="bg-white rounded-full h-2 transition-all duration-300"
              style={{ width: `${(answeredCount / totalWords) * 100}%` }}
            />
          </div>
        </div>

        <div className="p-8">
          {error && (
            <div className="bg-red-50 text-red-700 px-4 py-3 rounded-lg text-sm mb-6 border border-red-200">
              {error}
            </div>
          )}

          {/* Word navigation dots */}
          <div className="flex flex-wrap gap-2 mb-8 justify-center">
            {test.words.map((w, idx) => (
              <button
                key={w.id}
                onClick={() => { setCurrentWord(idx); setShowHint(false); setAudioError(""); }}
                className={`w-9 h-9 rounded-full text-sm font-semibold transition-all ${
                  idx === currentWord
                    ? "bg-amber-500 text-white shadow-md scale-110"
                    : answers[w.id] !== undefined && answers[w.id] !== ""
                    ? "bg-amber-100 text-amber-700 hover:bg-amber-200"
                    : "bg-gray-100 text-gray-500 hover:bg-gray-200"
                }`}
              >
                {idx + 1}
              </button>
            ))}
          </div>

          {/* Current word */}
          <div className="bg-gray-50 rounded-xl p-8 mb-6">
            <div className="flex items-center justify-between mb-4">
              <span className="text-sm font-medium text-gray-500">
                Word {currentWord + 1} of {totalWords}
              </span>
              <span className={`text-xs font-semibold px-3 py-1 rounded-full ${getDifficultyColor(word.difficulty)}`}>
                {word.difficulty}
              </span>
            </div>

            {/* Play audio button */}
            <div className="flex flex-col items-center mb-6">
              <button
                onClick={playAudio}
                disabled={audioLoading}
                className="flex items-center gap-3 px-8 py-4 bg-gradient-to-r from-amber-500 to-orange-500 text-white rounded-xl font-semibold hover:from-amber-600 hover:to-orange-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-lg hover:shadow-xl text-lg"
              >
                <Volume2 size={24} className={audioLoading ? "animate-pulse" : ""} />
                {audioLoading ? "Loading..." : "Play Word"}
              </button>
              {audioError && (
                <p className="text-red-500 text-sm mt-2">{audioError}</p>
              )}
              <p className="text-gray-400 text-sm mt-3">
                Listen to the word, then type your spelling below
              </p>
            </div>

            {/* Hint toggle */}
            {word.hint && (
              <div className="mb-6">
                <button
                  onClick={() => setShowHint(!showHint)}
                  className="flex items-center gap-2 mx-auto px-4 py-2 text-sm font-medium text-amber-600 bg-amber-50 rounded-lg hover:bg-amber-100 transition-colors"
                >
                  <Lightbulb size={16} />
                  {showHint ? "Hide Hint" : "Show Hint"}
                </button>
                {showHint && (
                  <div className="mt-3 text-center text-gray-600 italic bg-amber-50 rounded-lg px-4 py-3 border border-amber-200">
                    {word.hint}
                  </div>
                )}
              </div>
            )}

            {/* Spelling input */}
            <div className="flex justify-center">
              <input
                type="text"
                value={answers[word.id] ?? ""}
                onChange={(e) => handleAnswerChange(word.id, e.target.value)}
                className="w-72 text-center text-2xl font-bold px-4 py-3 border-2 border-gray-300 rounded-xl focus:ring-2 focus:ring-amber-500 focus:border-amber-500 transition-colors tracking-widest"
                placeholder="Type the word..."
                autoFocus
                autoComplete="off"
                autoCorrect="off"
                spellCheck={false}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    if (currentWord < totalWords - 1) {
                      setCurrentWord(currentWord + 1);
                      setShowHint(false);
                      setAudioError("");
                    }
                  }
                }}
              />
            </div>
          </div>

          {/* Navigation buttons */}
          <div className="flex items-center justify-between">
            <button
              onClick={() => {
                if (currentWord > 0) {
                  setCurrentWord(currentWord - 1);
                  setShowHint(false);
                  setAudioError("");
                } else {
                  onCancel();
                }
              }}
              className="flex items-center gap-2 px-5 py-2.5 text-gray-600 hover:text-gray-800 hover:bg-gray-100 rounded-lg transition-colors"
            >
              <ArrowLeft size={18} />
              {currentWord > 0 ? "Previous" : "Cancel"}
            </button>

            {currentWord < totalWords - 1 ? (
              <button
                onClick={() => { setCurrentWord(currentWord + 1); setShowHint(false); setAudioError(""); }}
                className="flex items-center gap-2 px-5 py-2.5 bg-amber-500 text-white rounded-lg hover:bg-amber-600 transition-colors"
              >
                Next
                <ArrowRight size={18} />
              </button>
            ) : (
              <button
                onClick={handleSubmit}
                disabled={!allAnswered || loading}
                className="flex items-center gap-2 px-6 py-2.5 bg-gradient-to-r from-amber-500 to-orange-500 text-white rounded-lg hover:from-amber-600 hover:to-orange-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-md"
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
