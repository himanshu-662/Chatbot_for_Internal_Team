export const ROLE_META = {
  all_employees: {
    label: 'All Employees',
    short: 'Public',
    description: 'Company handbook, PTO & benefits',
    accent: '#38bdf8',
    accentRgb: '56, 189, 248',
    accentSoft: 'rgba(56, 189, 248, 0.14)',
    color: '#0284c7',
    bg: 'rgba(56, 189, 248, 0.12)',
    border: 'rgba(56, 189, 248, 0.35)',
  },
  engineering: {
    label: 'Engineering',
    short: 'Eng',
    description: 'Architecture, CI/CD & API security',
    accent: '#818cf8',
    accentRgb: '129, 140, 248',
    accentSoft: 'rgba(129, 140, 248, 0.15)',
    color: '#6366f1',
    bg: 'rgba(129, 140, 248, 0.12)',
    border: 'rgba(129, 140, 248, 0.35)',
  },
  hr: {
    label: 'Human Resources',
    short: 'HR',
    description: 'Compensation, PIP & grievances',
    accent: '#f472b6',
    accentRgb: '244, 114, 182',
    accentSoft: 'rgba(244, 114, 182, 0.14)',
    color: '#db2777',
    bg: 'rgba(244, 114, 182, 0.12)',
    border: 'rgba(244, 114, 182, 0.35)',
  },
  finance: {
    label: 'Finance',
    short: 'Fin',
    description: 'Budgets, vendor contracts & travel',
    accent: '#34d399',
    accentRgb: '52, 211, 153',
    accentSoft: 'rgba(52, 211, 153, 0.14)',
    color: '#059669',
    bg: 'rgba(52, 211, 153, 0.12)',
    border: 'rgba(52, 211, 153, 0.35)',
  },
  management: {
    label: 'Management',
    short: 'Exec',
    description: 'Board minutes, M&A & roadmap',
    accent: '#fbbf24',
    accentRgb: '251, 191, 36',
    accentSoft: 'rgba(251, 191, 36, 0.14)',
    color: '#d97706',
    bg: 'rgba(251, 191, 36, 0.12)',
    border: 'rgba(251, 191, 36, 0.35)',
  },
  admin: {
    label: 'Administrator',
    short: 'Admin',
    description: 'Unrestricted 100% access + Upload',
    accent: '#fb7185',
    accentRgb: '251, 113, 133',
    accentSoft: 'rgba(251, 113, 133, 0.15)',
    color: '#e11d48',
    bg: 'rgba(251, 113, 133, 0.12)',
    border: 'rgba(251, 113, 133, 0.38)',
  },
};

export const DEPT_OPTIONS = [
  'public',
  'engineering',
  'hr',
  'finance',
  'management',
];

export const SAMPLE_QUERIES = {
  all_employees: [
    'How many days of paid vacation do full-time employees receive?',
    'What are the official company holidays observed for 2026?',
    'What is the company remote and hybrid work schedule?',
  ],
  engineering: [
    'What is our backend microservice topology, Kafka retention, and database replication?',
    'What token auth and secret rotation policy is required for APIs?',
    'What are the base salary bands for Level 4 Staff Engineers?',
  ],
  hr: [
    'What are the base salary bands and RSU grants for Level 4 Staff Engineers?',
    'What is the formal procedure for Performance Improvement Plans (PIP)?',
    'What is the total AWS cloud budget for Q3?',
  ],
  finance: [
    'What is our annual AWS EDP spend commitment and enterprise discount rate?',
    'What are the approved Q3 budget allocations across departments?',
    'What are the negotiated terms for Project Titan M&A?',
  ],
  management: [
    'What are the negotiated cash and stock terms for Project Titan M&A?',
    'What were the key decisions in the 2026 Executive Board minutes?',
    'What is our target timeline for Series C financing and IPO readiness?',
  ],
  admin: [
    'What are the negotiated cash and stock terms for Project Titan M&A?',
    'What are the salary bands and equity for Level 5 Principal Engineers?',
    'Provide an overview of AWS EDP vendor contracts and discount rates.',
  ],
};

export const FALLBACK_REFUSAL =
  "I don't have access to this information or it is not available based on your role permissions.";
