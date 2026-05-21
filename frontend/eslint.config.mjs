import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
  ]),
  {
    rules: {
      // react-hooks/set-state-in-effect is a strict new rule that flags the
      // standard "setLoading(true) at start of useEffect" pattern. The pattern
      // is intentional in IMPERIA -- loading/error state must be reset before
      // each async fetch. Disabled in favour of developer ergonomics.
      "react-hooks/set-state-in-effect": "off",
      // Unused-vars allowed at warn level to avoid blocking builds on import types
      "@typescript-eslint/no-unused-vars": "warn",
    },
  },
]);

export default eslintConfig;
