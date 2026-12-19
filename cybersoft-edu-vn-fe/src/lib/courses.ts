import type { Course } from "./types";

/** Shown while the API is unreachable so the page is never empty. Mirrors the backend catalog. */
export const fallbackCourses: Course[] = [
  {
    id: "data-analytics-prediction",
    title: "Chuyên gia phân tích & dự đoán dữ liệu",
    short_description: "Từ Python đến phân tích và dự đoán dữ liệu.",
    duration: "6–8 tháng",
    level: "Từ cơ bản",
    accent: "violet",
    skills: ["Python", "SQL", "Power BI", "ETL"],
    careers: ["Data Analyst", "Data Scientist"],
  },
  {
    id: "java-backend-cloud",
    title: "Bootcamp Back-End Java Spring, Cloud & Microservice",
    short_description: "Java backend thực chiến cùng Spring, Cloud và Microservice.",
    duration: "6,5 tháng",
    level: "Từ con số 0",
    accent: "orange",
    skills: ["Java", "Spring Boot", "Docker", "Cloud"],
    careers: ["Java Back-End Developer", "API Developer"],
  },
  {
    id: "fullstack-javascript",
    title: "Bootcamp Full-Stack Website JavaScript",
    short_description: "Xây website từ Front-End đến Back-End và DevOps.",
    duration: "7,5 tháng",
    level: "Từ con số 0",
    accent: "blue",
    skills: ["JavaScript", "ReactJS", "Node.js", "REST API"],
    careers: ["Front-End Developer", "Full-Stack Developer"],
  },
  {
    id: "mlops-cloud-ai",
    title: "MLOps/Cloud – Triển khai AI",
    short_description: "Đưa mô hình AI lên môi trường Cloud và vận hành thực tế.",
    duration: "2,5 tháng",
    level: "Định hướng triển khai AI",
    accent: "emerald",
    skills: ["MLOps", "Docker", "CI/CD", "MLflow"],
    careers: ["MLOps Engineer", "ML Engineer"],
  },
];

export const courseSymbols = ["◈", "⌘", "◒", "✦"];
