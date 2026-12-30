import StudentImport from './components/StudentImport.jsx'

// The levels that the Explorer page can show, from top to bottom. One page
// shows all of them, and these lists say how they differ.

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

const faculty = {
  path: 'faculties',
  superAdminOnly: true,
  singular: 'faculty',
  plural: 'Faculties',
  fields: [
    { ...nameField, placeholder: 'School of Engineering' },
    { ...codeField, placeholder: 'SOE' },
  ],
  describe: nameAndCode,
}

export const STRUCTURE_LEVELS = [
  faculty,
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
    hint: 'Open a section to see its students.',
    Extra: StudentImport, // shown below the list
  },
]

function describeFloor(floor) {
  if (floor === 0) return 'ground floor'
  return floor < 0 ? `basement ${-floor}` : `floor ${floor}`
}

export const VENUE_LEVELS = [
  // Faculties are managed on the Structure page. Here you only choose one.
  { ...faculty, readOnly: true },
  {
    path: 'buildings',
    singular: 'building',
    plural: 'Buildings',
    parentField: 'faculty_id',
    fields: [
      { ...nameField, placeholder: 'Engineering Block' },
      { ...codeField, placeholder: 'EB' },
    ],
    describe: nameAndCode,
  },
  {
    path: 'rooms',
    singular: 'room',
    plural: 'Rooms',
    parentField: 'building_id',
    fields: [
      { ...nameField, label: 'Room', maxLength: 40, placeholder: '101' },
      {
        name: 'floor',
        label: 'Floor (0 is the ground floor)',
        type: 'number',
        min: -5,
        max: 100,
        placeholder: '1',
      },
    ],
    describe: (item) => `${item.name} (${describeFloor(item.floor)})`,
    title: (item) => `Room ${item.name}`, // of the room's own page
    hint: 'Open a room to set up its benches.',
    deleteNote: 'Its bench layout will be deleted too.',
  },
]
