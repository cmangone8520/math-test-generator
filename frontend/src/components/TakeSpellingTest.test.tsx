// @vitest-environment jsdom

import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SpellingTest } from "../api";
import TakeSpellingTest from "./TakeSpellingTest";

const test: SpellingTest = {
  id: 8,
  student_name: "Ada",
  age: 10,
  grade_level: 5,
  num_words: 1,
  score: 0,
  total_words: 1,
  completed: false,
  created_at: "2026-04-13T00:00:00",
  completed_at: null,
  words: [{ id: 20, word: "apple", hint: "A fruit", difficulty: "easy", student_answer: null, is_correct: null }],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Given a student taking a spelling test", () => {
  it("When pronunciation fails to load, then the error clears loading and the student can still answer", async () => {
    class MockAudio {
      static latest: MockAudio;
      onerror: (() => void) | null = null;
      load = vi.fn();
      pause = vi.fn();

      constructor(public url: string) {
        MockAudio.latest = this;
      }
    }
    vi.stubGlobal("Audio", MockAudio);
    const result = { ...test, completed: true, score: 1 };
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(Response.json(result));
    vi.stubGlobal("fetch", fetchMock);
    const submitted = vi.fn();

    render(<TakeSpellingTest test={test} onTestSubmitted={submitted} onCancel={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Play Word" }));
    const audio = MockAudio.latest;
    expect(new URL(audio.url).pathname).toBe("/api/spelling/words/20/tts");
    expect(audio.load).toHaveBeenCalledOnce();
    expect(screen.getByRole<HTMLButtonElement>("button", { name: "Loading..." }).disabled).toBe(true);

    act(() => audio.onerror?.());
    expect(screen.getByText(/audio not available/i)).toBeTruthy();
    expect(screen.getByRole<HTMLButtonElement>("button", { name: "Play Word" }).disabled).toBe(false);
    fireEvent.change(screen.getByPlaceholderText("Type the word..."), { target: { value: "apple" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit Test" }));

    await waitFor(() => expect(submitted).toHaveBeenCalledWith(result));
    const [input, options] = fetchMock.mock.calls[0];
    expect(new URL(String(input)).pathname).toBe("/api/spelling/tests/8/submit");
    expect(JSON.parse(String(options?.body))).toEqual({ answers: [{ word_id: 20, student_answer: "apple" }] });
  });
});
