/**
 * Shared R&D research domains used across Proposal Upload (Researcher)
 * and the R&D Reference Library domain filter (Common User).
 */
export const RESEARCH_DOMAINS: string[] = [
  'Artificial Intelligence',
  'Machine Learning',
  'Natural Language Processing',
  'Computer Vision',
  'Data Science & Vector Search',
  'Computer Science',
  'Cybersecurity',
  'Blockchain & Distributed Systems',
  'Quantum Computing',
  'Cloud & Distributed Systems',
  'IoT & Edge Computing',
  'Robotics & Automation',
  'Healthcare & Medical AI',
  'Biomedical Engineering',
  'Biotechnology',
  'Renewable Energy & Smart Grid',
  'FinTech & Fraud Detection',
  'Mechanical Engineering',
  'Electrical Engineering',
  'Civil Engineering',
  'Aerospace & Defense',
  'Nanotechnology',
  'Environmental Science',
  'Business & Management',
  'Mathematics',
  'Physics',
  'Chemistry',
  'Other',
];

/** Merge the standard RESEARCH_DOMAINS list with any additional dynamic domains. */
export function mergeResearchDomains(extraDomains: string[]): string[] {
  const known = new Set(RESEARCH_DOMAINS);
  const extras = Array.from(new Set(extraDomains.filter((d) => d && !known.has(d)))).sort();
  return [...RESEARCH_DOMAINS, ...extras];
}
