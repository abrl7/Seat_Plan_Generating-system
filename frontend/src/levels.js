// The five levels of the university structure, from top to bottom.
// One page shows all of them, and this list says how they differ.

const nameField = {
  name: 'name',
  label: 'Name',
  type: 'text',
  maxLength: 120,
}

const codeField = {
  name: 'code',
  label: 'Code',
  type: 'text',
  maxLength: 20,
  pattern: '[A-Za-z0-9\\-]+',
  title: 'Letters, numbers and hyphens only',
}

const nameAndCode = (item) => `${item.name} (${item.code})`

export const LEVELS = [
  {
    path: 'faculties',
    superAdminOnly: true,
    singular: 'faculty',
    plural: 'Faculties',
    fields: [
      { ...nameField, placeholder: 'School of Engineering' },
      { ...codeField, placeholder: 'SOE' },
    ],
    describe: nameAndCode,
  },
  {
    path: 'departments',
    singular: 'department',
    plural: 'Departments',
    parentField: 'faculty_id',
    fields: [
      { ...nameField, placeholder: 'Computer and Software' },
      { ...codeField, placeholder: 'DCS' },
    ],
    describe: nameAndCode,
  },
  {
    path: 'courses',
    singular: 'course',
    plural: 'Courses',
    parentField: 'department_id',
    fields: [
      { ...nameField, placeholder: 'BE Computer' },
      { ...codeField, placeholder: 'BCE' },
    ],
    describe: nameAndCode,
  },
  {
    path: 'batches',
    singular: 'batch',
    plural: 'Batches',
    parentField: 'course_id',
    fields: [
      {
        name: 'intake_year',
        label: 'Intake year',
        type: 'number',
        min: 1950,
        max: 2150,
        placeholder: '2023',
      },
    ],
    describe: (item) => `${item.intake_year} intake`,
    hint: 'A new batch starts with Section A. Open it to add more sections.',
    deleteNote: 'Its sections will be deleted too.',
  },
  {
    path: 'sections',
    singular: 'section',
    plural: 'Sections',
    parentField: 'batch_id',
    fields: [{ ...codeField, name: 'name', label: 'Section', placeholder: 'B' }],
    describe: (item) => `Section ${item.name}`,
  },
]
