export const ROLE_META = {
  all_employees: {
    label: 'All Employees',
    short: 'Public',
    description: 'Company handbook, PTO & benefits',
    color: '#2563eb',
    bg: '#eff6ff',
    border: '#bfdbfe',
  },
  engineering: {
    label: 'Engineering',
    short: 'Eng',
    description: 'Architecture, CI/CD & API security',
    color: '#7c3aed',
    bg: '#f5f3ff',
    border: '#ddd6fe',
  },
  hr: {
    label: 'Human Resources',
    short: 'HR',
    description: 'Compensation, PIP & grievances',
    color: '#db2777',
    bg: '#fdf2f8',
    border: '#fbcfe8',
  },
  finance: {
    label: 'Finance',
    short: 'Fin',
    description: 'Budgets, vendor contracts & travel',
    color: '#059669',
    bg: '#ecfdf5',
    border: '#a7f3d0',
  },
  management: {
    label: 'Management',
    short: 'Exec',
    description: 'Board minutes, M&A & roadmap',
    color: '#d97706',
    bg: '#fffbeb',
    border: '#fde68a',
  },
  admin: {
    label: 'Administrator',
    short: 'Admin',
    description: 'Unrestricted 100% access + Upload',
    color: '#dc2626',
    bg: '#fef2f2',
    border: '#fecaca',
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
