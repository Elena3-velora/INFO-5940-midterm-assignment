// NFR-503: `eslint` reports no errors. The script existed from Step 12; the
// dependency and this config did not, so `npm run lint` failed outright. Found
// by the team running it.
//
// Flat config (ESLint 9). Type-aware linting is deliberately NOT enabled: the
// project already runs `tsc --noEmit` in the same gate, so turning on
// `projectService` would double the type-checking cost of every lint run for
// rules tsc already enforces.

import js from '@eslint/js'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import globals from 'globals'
import tseslint from 'typescript-eslint'

export default tseslint.config(
  { ignores: ['dist', 'coverage', 'node_modules'] },
  {
    files: ['**/*.{ts,tsx}'],
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.browser,
    },
    plugins: {
      'react-hooks': reactHooks,
      'react-refresh': reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      'react-refresh/only-export-components': ['warn', { allowConstantExport: true }],

      // V-6 / P-FE-8: localStorage is prohibited; sessionStorage holds the
      // session id and nothing else. A lint rule is a weak guard next to the
      // test that asserts it, but it fails at the point the line is written.
      'no-restricted-globals': ['error', { name: 'localStorage', message: 'NFR-101: sessionStorage only, session id only.' }],

      // NFR-103 has no frontend analogue, but a stray console.log in a privacy
      // app is still content leaving the component it belonged to.
      'no-console': ['error', { allow: ['warn', 'error'] }],

      '@typescript-eslint/no-unused-vars': ['error', { argsIgnorePattern: '^_' }],
    },
  },
  {
    // Tests stub globals and assert on shapes the app never constructs.
    files: ['**/*.test.{ts,tsx}', 'src/test-setup.ts'],
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
    rules: {
      'no-restricted-globals': 'off',
      '@typescript-eslint/no-explicit-any': 'off',
    },
  },
)
