export type Course = {
  id: string;
  title: string;
  short_description: string;
  duration: string;
  level: string;
  accent: "violet" | "orange" | "blue" | "emerald" | string;
  skills: string[];
  careers: string[];
};

export type ChatMessage = { role: "user" | "assistant"; content: string };

export type Recommendation = { course: Course; reason: string };

export type SourceChunk = { chunk_id: string; document_id: string; title: string; text: string };

export type AdvisorResponse = {
  answer: string;
  recommendations: Recommendation[];
  seed_entities: string[];
  sources: SourceChunk[];
};
