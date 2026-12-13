/**
 * API client for the Math Test Generator backend.
 *
 * Every exported function maps 1-to-1 to a FastAPI endpoint.
 * The base URL defaults to http://localhost:8000 and can be overridden
 * via the VITE_API_URL environment variable (set in .env or at build time).
 *
 * @module api
 */

/** Base URL for all API requests. */
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

// ---------------------------------------------------------------------------
// Math Test types
// ---------------------------------------------------------------------------

/** A single question within a math test, including student answer and grading. */
export interface Question {
  id: number;
  question_text: string;
  correct_answer: number;
  student_answer: number | null;
  is_correct: boolean | null;
  operation: string;
  difficulty: string;
  correct_equation: string | null;
  student_equation: string | null;
  equation_correct: boolean | null;
}

/** Full math test record including all questions. */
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

/** Lightweight math test record (no questions) used in history listings. */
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

/** Payload for POST /api/tests — creates a new math test. */
export interface CreateTestRequest {
  student_name: string;
  age: number;
  grade_level: number;
  num_questions: number;
}

/** A single answer submission within a math test. */
export interface AnswerSubmit {
  question_id: number;
  student_answer: number;
  student_equation?: string;
}

/** Create a new math test with generated problems. */
export async function createTest(data: CreateTestRequest): Promise<Test> {
  const res = await fetch(`${API_URL}/api/tests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to create test");
  return res.json();
}

/** Submit answers for a math test and receive graded results. */
export async function submitTest(testId: number, answers: AnswerSubmit[]): Promise<Test> {
  const res = await fetch(`${API_URL}/api/tests/${testId}/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ answers }),
  });
  if (!res.ok) throw new Error("Failed to submit test");
  return res.json();
}

/** List all math tests, optionally filtered by student name. */
export async function getTests(studentName?: string): Promise<TestSummary[]> {
  const params = studentName ? `?student_name=${encodeURIComponent(studentName)}` : "";
  const res = await fetch(`${API_URL}/api/tests${params}`);
  if (!res.ok) throw new Error("Failed to fetch tests");
  return res.json();
}

/** Fetch a single math test with all questions and answers. */
export async function getTest(testId: number): Promise<Test> {
  const res = await fetch(`${API_URL}/api/tests/${testId}`);
  if (!res.ok) throw new Error("Failed to fetch test");
  return res.json();
}

/** Create a fresh test with the same parameters as the given test. */
export async function retakeTest(testId: number): Promise<Test> {
  const res = await fetch(`${API_URL}/api/tests/${testId}/retake`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to retake test");
  return res.json();
}

/** Permanently delete a math test and its questions. */
export async function deleteTest(testId: number): Promise<void> {
  const res = await fetch(`${API_URL}/api/tests/${testId}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete test");
}

// ---------------------------------------------------------------------------
// Admin / Auth API
// ---------------------------------------------------------------------------

/** JWT response returned after successful admin login or setup. */
export interface TokenResponse {
  access_token: string;
  token_type: string;
  username: string;
}

/** Check whether an admin account has been created yet. */
export async function adminStatus(): Promise<{ admin_exists: boolean }> {
  const res = await fetch(`${API_URL}/api/admin/status`);
  if (!res.ok) throw new Error("Failed to check admin status");
  return res.json();
}

/** Create the first admin account (only works when no admin exists; needs the console setup code). */
export async function adminSetup(
  username: string,
  password: string,
  setupCode: string,
): Promise<TokenResponse> {
  const res = await fetch(`${API_URL}/api/admin/setup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password, setup_code: setupCode }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Setup failed" }));
    throw new Error(err.detail || "Setup failed");
  }
  return res.json();
}

/** Authenticate as admin and receive a JWT token. */
export async function adminLogin(username: string, password: string): Promise<TokenResponse> {
  const res = await fetch(`${API_URL}/api/admin/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Login failed" }));
    throw new Error(err.detail || "Login failed");
  }
  return res.json();
}

/** Verify that an existing JWT token is still valid. */
export async function adminVerify(token: string): Promise<{ authenticated: boolean; username: string }> {
  const res = await fetch(`${API_URL}/api/admin/verify`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Token invalid");
  return res.json();
}

// ---------------------------------------------------------------------------
// Allowance API
// ---------------------------------------------------------------------------

/** Per-test detail within a student's allowance breakdown. */
export interface AllowanceTestDetail {
  test_id: number;
  test_type: string;  // "math" or "spelling"
  score: number;
  total_questions: number;
  percentage: number;
  allowance: number;
  grade_level: number;
  created_at: string;
  completed_at: string | null;
}

/** Allowance summary for a single student (total, average, per-test). */
export interface StudentAllowance {
  student_name: string;
  total_tests: number;
  total_allowance: number;
  average_percentage: number;
  tests: AllowanceTestDetail[];
}

/** Aggregate allowance data across all students (admin view). */
export interface AllowanceSummary {
  total_allowance: number;
  total_tests: number;
  students: StudentAllowance[];
}

/** Fetch allowance summary (admin-only, requires JWT). */
export async function getAllowance(token: string, studentName?: string): Promise<AllowanceSummary> {
  const params = studentName ? `?student_name=${encodeURIComponent(studentName)}` : "";
  const res = await fetch(`${API_URL}/api/admin/allowance${params}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to fetch allowance data");
  return res.json();
}

/** Fetch allowance for a specific student (public, no auth required). */
export async function getStudentAllowance(studentName: string): Promise<StudentAllowance> {
  const res = await fetch(`${API_URL}/api/student/allowance/${encodeURIComponent(studentName)}`);
  if (!res.ok) throw new Error("Failed to fetch student allowance");
  return res.json();
}

// ---------------------------------------------------------------------------
// Spelling API
// ---------------------------------------------------------------------------

/** A single word within a spelling test, including student answer and grading. */
export interface SpellingWord {
  id: number;
  word: string;
  hint: string | null;
  difficulty: string;
  student_answer: string | null;
  is_correct: boolean | null;
}

/** Full spelling test record including all words. */
export interface SpellingTest {
  id: number;
  student_name: string;
  age: number;
  grade_level: number;
  num_words: number;
  score: number;
  total_words: number;
  completed: boolean;
  created_at: string;
  completed_at: string | null;
  words: SpellingWord[];
}

/** Lightweight spelling test record (no words) used in history listings. */
export interface SpellingTestSummary {
  id: number;
  student_name: string;
  age: number;
  grade_level: number;
  num_words: number;
  score: number;
  total_words: number;
  completed: boolean;
  created_at: string;
  completed_at: string | null;
  percentage: number;
}

/** Payload for POST /api/spelling/tests — creates a new spelling test. */
export interface CreateSpellingTestRequest {
  student_name: string;
  age: number;
  grade_level: number;
  num_words: number;
}

/** A single answer submission within a spelling test. */
export interface SpellingAnswerSubmit {
  word_id: number;
  student_answer: string;
}

/** Create a new spelling test with generated words. */
export async function createSpellingTest(data: CreateSpellingTestRequest): Promise<SpellingTest> {
  const res = await fetch(`${API_URL}/api/spelling/tests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to create spelling test");
  return res.json();
}

/** Submit answers for a spelling test and receive graded results. */
export async function submitSpellingTest(testId: number, answers: SpellingAnswerSubmit[]): Promise<SpellingTest> {
  const res = await fetch(`${API_URL}/api/spelling/tests/${testId}/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ answers }),
  });
  if (!res.ok) throw new Error("Failed to submit spelling test");
  return res.json();
}

/** List all spelling tests, optionally filtered by student name. */
export async function getSpellingTests(studentName?: string): Promise<SpellingTestSummary[]> {
  const params = studentName ? `?student_name=${encodeURIComponent(studentName)}` : "";
  const res = await fetch(`${API_URL}/api/spelling/tests${params}`);
  if (!res.ok) throw new Error("Failed to fetch spelling tests");
  return res.json();
}

/** Fetch a single spelling test with all words and answers. */
export async function getSpellingTest(testId: number): Promise<SpellingTest> {
  const res = await fetch(`${API_URL}/api/spelling/tests/${testId}`);
  if (!res.ok) throw new Error("Failed to fetch spelling test");
  return res.json();
}

/** Create a fresh spelling test with the same parameters. */
export async function retakeSpellingTest(testId: number): Promise<SpellingTest> {
  const res = await fetch(`${API_URL}/api/spelling/tests/${testId}/retake`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to retake spelling test");
  return res.json();
}

/** Delete a spelling test by ID (permanent). */
export async function deleteSpellingTest(testId: number): Promise<void> {
  const res = await fetch(`${API_URL}/api/spelling/tests/${testId}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete spelling test");
}

/** Build the URL for the text-to-speech audio endpoint for a word. */
export function getSpellingTtsUrl(word: string): string {
  return `${API_URL}/api/spelling/tts/${encodeURIComponent(word)}`;
}

// ---------------------------------------------------------------------------
// Allowance Billing API
// ---------------------------------------------------------------------------

/** A single audit-trail entry for a bill action (pay, adjust, etc.). */
export interface AllowanceTransaction {
  id: number;
  student_name: string;
  bill_id: number | null;
  transaction_type: string;
  amount: number;
  note: string | null;
  created_at: string;
}

/** A weekly allowance bill for one student, with its transaction history. */
export interface AllowanceBill {
  id: number;
  student_name: string;
  period_start: string;
  period_end: string;
  earned_amount: number;
  adjustment: number;
  total_due: number;
  paid: boolean;
  paid_at: string | null;
  created_at: string;
  transactions: AllowanceTransaction[];
}

/** Collection of bills with aggregate paid/unpaid totals. */
export interface AllowanceBillSummary {
  bills: AllowanceBill[];
  total_unpaid: number;
  total_paid: number;
}

/** Fetch bills for the current (or specified) billing period (admin-only). */
export async function getBills(
  token: string,
  studentName?: string,
  periodStart?: string,
  periodEnd?: string,
): Promise<AllowanceBillSummary> {
  const params = new URLSearchParams();
  if (studentName) params.set("student_name", studentName);
  if (periodStart) params.set("period_start", periodStart);
  if (periodEnd) params.set("period_end", periodEnd);
  const qs = params.toString() ? `?${params.toString()}` : "";
  const res = await fetch(`${API_URL}/api/admin/bills${qs}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to fetch bills");
  return res.json();
}

/** Fetch all historical bills across all periods (admin-only). */
export async function getBillsHistory(token: string): Promise<AllowanceBillSummary> {
  const res = await fetch(`${API_URL}/api/admin/bills/history`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to fetch bill history");
  return res.json();
}

/** Mark a bill as paid (admin-only). */
export async function markBillPaid(token: string, billId: number): Promise<AllowanceBill> {
  const res = await fetch(`${API_URL}/api/admin/bills/${billId}/pay`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to mark bill as paid");
  return res.json();
}

/** Undo a paid status — mark the bill as unpaid again (admin-only). */
export async function markBillUnpaid(token: string, billId: number): Promise<AllowanceBill> {
  const res = await fetch(`${API_URL}/api/admin/bills/${billId}/unpay`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to undo payment");
  return res.json();
}

/** Add or subtract an amount from a bill with an optional note (admin-only). */
export async function adjustBill(
  token: string,
  billId: number,
  amount: number,
  note?: string,
): Promise<AllowanceBill> {
  const res = await fetch(`${API_URL}/api/admin/bills/${billId}/adjust`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ amount, note }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Adjustment failed" }));
    throw new Error(err.detail || "Adjustment failed");
  }
  return res.json();
}
