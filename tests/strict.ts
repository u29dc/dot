// Compile-only checks. Relaxing a guard makes its expected diagnostic disappear.
export function checkStrictTypes(values: string[], options: { name?: string }, input: unknown) {
	// @ts-expect-error An indexed value may be absent.
	const first: string = values[0];
	// @ts-expect-error Optional properties distinguish absence from explicit undefined.
	options.name = undefined;
	// @ts-expect-error Unknown input needs validation.
	const text: string = input;
	// @ts-expect-error A missing value cannot stand in for a string.
	const missing: string = null;
	return { first, text, missing };
}
