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
    // 存量技术债降级为 warning，不阻断 CI（类型安全仍由 tsc 严格把关）：
    // - no-explicit-any: 全项目大量显式 any
    // - set-state-in-effect: 3 处受控状态重置模式(hydration 标志/外部开关重置)，
    //   逻辑正确，重构(key/reducer)风险大于收益
    rules: {
      "@typescript-eslint/no-explicit-any": "warn",
      "react-hooks/set-state-in-effect": "warn",
    },
  },
]);

export default eslintConfig;
