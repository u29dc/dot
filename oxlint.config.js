// Bun 1.4.5 has fmt but no native lint command. Read the shared rules directly
// and map the Bun test rules to Oxlint's equivalent Jest checks.
import { lint } from "./bunfig.toml";

export default {
	categories: lint.categories,
	ignorePatterns: lint.ignorePatterns,
	plugins: [...lint.plugins, "jest"],
	rules: Object.fromEntries(Object.entries(lint.rules).map(([name, value]) => [name.replace(/^bun:test\//, "jest/"), value])),
};
