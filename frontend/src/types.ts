// Shapes of the data returned by the FastAPI backend.

export type MasteryStatus = 'established' | 'uncertain' | 'misconception' | 'not_assessed';

export type MasterySummary = Record<MasteryStatus, number> & { total: number };

export type ConceptMastery = { status: MasteryStatus; correct: number; total: number };

export type Concept = {
  id?: string;
  name: string;
  definition?: string;
  learning_objective?: string;
  prerequisites?: string[];
  misconceptions?: string[];
  source_refs?: string[];
};

export type Chapter = { title: string; description?: string; concepts: Concept[] };

export type KnowledgeMap = { title?: string; description?: string; chapters?: Chapter[] };

export type CourseSummary = {
  id: string;
  title: string;
  description?: string;
  status: 'processing' | 'ready' | 'failed' | string;
  created_at?: string;
  concepts_count: number;
  mastery_summary: MasterySummary;
};

export type AssessmentKind = 'diagnostic' | 'exam';

export type AssessmentHistoryItem = {
  id: string;
  kind: AssessmentKind;
  status: 'active' | 'completed';
  percentage: number | null;
  score: number | null;
  total: number;
  created_at: string;
};

export type StudyTask = {
  title: string;
  description: string;
  concept_id?: string | null;
  priority: 'high' | 'medium' | 'low' | string;
};

export type StudyPlan = { summary: string; tasks: StudyTask[]; created_at?: string };

export type Course = CourseSummary & {
  knowledge_map: KnowledgeMap;
  mastery: Record<string, ConceptMastery>;
  documents: Array<{ filename: string; pages: number }>;
  assessments: AssessmentHistoryItem[];
  study_plan: StudyPlan | null;
};

export type Question = {
  id: string;
  question: string;
  options: Record<string, string>;
  concept_id: string;
  difficulty?: string;
  demo?: boolean;
};

export type QuizDetail = {
  question_id: string;
  question?: string;
  options?: Record<string, string>;
  answer?: string | null;
  correct_answer?: string;
  correct: boolean;
  explanation?: string;
  concept_id?: string;
  source_refs?: string[];
};

export type QuizResult = {
  score: number;
  total: number;
  percentage: number;
  details: QuizDetail[];
  concept_performance: Record<string, { total: number; correct: number }>;
};

export type Assessment = {
  id: string;
  kind: AssessmentKind;
  course_id: string;
  course_title: string;
  status: 'active' | 'completed';
  questions: Question[];
  answers: Record<string, string>;
  results: QuizResult | null;
};

export type LessonStage = 'motivate' | 'establish' | 'connect' | 'verify';

export type CheckResult = {
  answer: string;
  correct: boolean;
  correct_answer: string;
  explanation: string;
};

export type TeachingSession = {
  id: string;
  course_id: string;
  concept_id: string;
  stage: LessonStage;
  status: 'active' | 'completed';
  stages: LessonStage[];
  history: Array<{ stage: LessonStage; content: string }>;
  content: string;
  check_question: Omit<Question, 'id'> | null;
  check_result: CheckResult | null;
  reflection: string;
  sources: Array<{ document_name: string; page: number }>;
};

export type Health = {
  status: string;
  demo_mode: boolean;
  ai_enabled: boolean;
  provider: string | null;
  model: string | null;
};

export type NextUpItem = {
  course_id: string;
  course_title: string;
  concept_id: string;
  definition: string;
  status: MasteryStatus;
};

export type DashboardCourse = {
  id: string;
  title: string;
  status: string;
  concepts_count: number;
  mastery_summary: MasterySummary;
  exams_count: number;
  checks_count: number;
};

export type Dashboard = Health & { courses: DashboardCourse[]; next_up: NextUpItem[] };

export type Badge = { id: string; name: string; description: string; earned: boolean };

export type Rewards = {
  points: number;
  level: number;
  level_progress: number;
  points_per_level: number;
  streak_days: number;
  lessons_passed: number;
  concepts_understood: number;
  badges: Badge[];
};
