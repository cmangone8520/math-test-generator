const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export interface Question {
  id: number;
  question_text: string;
  correct_answer: number;
  student_answer: number | null;
  is_correct: boolean | null;
  operation: string;
  difficulty: string;
}

export interface Test {
  id: number;
  student_name: string;
  age: number;
  grade_level: number;
  num_questions: number;
  score: number;
  total_questions: number;
  completed: boolean;
  created_at: string;
  completed_at: string | null;
  questions: Question[];
}

export interface TestSummary {
  id: number;
  student_name: string;
  age: number;
  grade_level: number;
  num_questions: number;
  score: number;
  total_questions: number;
  completed: boolean;
  created_at: string;
  completed_at: string | null;
  percentage: number;
}

export interface CreateTestRequest {
  student_name: string;
  age: number;
  grade_level: number;
  num_questions: number;
}

export interface AnswerSubmit {
  question_id: number;
  student_answer: number;
}

export async function createTest(data: CreateTestRequest): Promise<Test> {
  const res = await fetch(`${API_URL}/api/tests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to create test");
  return res.json();
}

export async function submitTest(testId: number, answers: AnswerSubmit[]): Promise<Test> {
  const res = await fetch(`${API_URL}/api/tests/${testId}/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ answers }),
  });
  if (!res.ok) throw new Error("Failed to submit test");
  return res.json();
}

export async function getTests(studentName?: string): Promise<TestSummary[]> {
  const params = studentName ? `?student_name=${encodeURIComponent(studentName)}` : "";
  const res = await fetch(`${API_URL}/api/tests${params}`);
  if (!res.ok) throw new Error("Failed to fetch tests");
  return res.json();
}

export async function getTest(testId: number): Promise<Test> {
  const res = await fetch(`${API_URL}/api/tests/${testId}`);
  if (!res.ok) throw new Error("Failed to fetch test");
  return res.json();
}

export async function retakeTest(testId: number): Promise<Test> {
  const res = await fetch(`${API_URL}/api/tests/${testId}/retake`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to retake test");
  return res.json();
}

export async function deleteTest(testId: number): Promise<void> {
  const res = await fetch(`${API_URL}/api/tests/${testId}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete test");
}
