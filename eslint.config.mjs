import js from '@eslint/js'
import reactHooks from 'eslint-plugin-react-hooks'
import tseslint from 'typescript-eslint'

// Project conventions (docs/CONVENTIONS.md) that must not depend on review.
const conventions = {
  'no-var': 'error',
  'func-style': ['error', 'expression'],
  'no-restricted-syntax': [
    'error',
    { selector: 'ChainExpression', message: 'Optional chaining (?.) is not allowed.' }
  ]
}

export default tseslint.config(
  { ignores: ['out/', 'node_modules/', '.logs/', 'backend/', 'dist/'] },
  {
    files: ['**/*.{ts,tsx}'],
    extends: [js.configs.recommended, tseslint.configs.recommended],
    rules: conventions
  },
  {
    files: ['src/renderer/**/*.{ts,tsx}'],
    plugins: { 'react-hooks': reactHooks },
    rules: reactHooks.configs.recommended.rules
  },
  {
    files: ['**/*.{js,mjs,cjs}'],
    extends: [js.configs.recommended],
    languageOptions: {
      globals: { require: 'readonly', process: 'readonly', __dirname: 'readonly', console: 'readonly' }
    },
    rules: conventions
  }
)
