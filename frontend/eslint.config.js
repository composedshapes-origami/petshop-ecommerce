import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["build", ".react-router", "app/api/generated", "node_modules"] },
  js.configs.recommended,
  ...tseslint.configs.strict,
  reactHooks.configs.flat.recommended,
  {
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
    rules: {
      "@typescript-eslint/consistent-type-imports": "error",
      "@typescript-eslint/no-unused-vars": [
        "error",
        { argsIgnorePattern: "^_", varsIgnorePattern: "^_" },
      ],
      // D30 (react/no-danger without the plugin): raw HTML only through the
      // components allowed below.
      "no-restricted-syntax": [
        "error",
        {
          selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']",
          message: "Use <RichHtml> (nh3-sanitised HTML) or <JsonLd>; raw HTML is banned (D30).",
        },
      ],
    },
  },
  {
    files: [
      "app/components/ui/RichHtml.tsx",
      "app/components/ui/JsonLd.tsx",
      "app/components/brand/BrandStyle.tsx",
    ],
    rules: { "no-restricted-syntax": "off" },
  },
);
