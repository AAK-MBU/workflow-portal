/**
 * Port of the parts of @rjsf/utils 6.5 `retrieveSchema` that B.4 needs: `dependencies` (property and schema
 * dependencies, incl. `oneOf` branches), `if`/`then`/`else`, and a shallow `allOf` merge. `$ref`/`definitions`
 * are outside B.4 (not resolved).
 */
import { isValid } from './validate';
import { getIn, getSchemaType, guessType, isObject, mergeSchemas, type Json, type Schema } from './utils';

export function retrieveSchema(schema: Json, formData?: Json): Schema {
	if (!isObject(schema)) return {};
	return retrieveSchemaInternal(schema, formData)[0] ?? {};
}

function retrieveSchemaInternal(schema: Json, formData: Json): Schema[] {
	if (!isObject(schema)) return [{}];
	const resolved = resolveSchema(schema, formData);
	return resolved.flatMap((s) => {
		let r: Schema = s;
		if ('if' in r) return resolveCondition(r, formData);
		if ('allOf' in r && Array.isArray(r.allOf)) {
			r = mergeAllOf(r);
		}
		return [r];
	});
}

/** Shallow allOf merge (approximation of json-schema-merge-allof for the simple cases). */
function mergeAllOf(schema: Schema): Schema {
	const { allOf, ...rest } = schema;
	let out: Schema = { ...rest };
	for (const part of allOf as Json[]) {
		if (!isObject(part)) continue;
		const p = retrieveSchema(part);
		out = mergeSchemas(out, p);
	}
	return out;
}

function resolveSchema(schema: Schema, formData: Json): Schema[] {
	if ('dependencies' in schema) {
		const resolvedSchemas = resolveDependencies(schema, formData);
		return resolvedSchemas.flatMap((s) => retrieveSchemaInternal(s, formData));
	}
	if ('allOf' in schema && Array.isArray(schema.allOf)) {
		return [{ ...schema, allOf: schema.allOf.map((x: Json) => retrieveSchemaInternal(x, formData)[0]) }];
	}
	return [schema];
}

function resolveCondition(schema: Schema, formData: Json): Schema[] {
	const { if: expression, then, else: otherwise, ...rest } = schema;
	const conditionValue = isValid(expression, formData || {});
	let resolvedSchemas: Schema[] = [rest];
	let schemas: Schema[] = [];
	const conditional = conditionValue ? then : otherwise;
	if (conditional && typeof conditional !== 'boolean') {
		schemas = schemas.concat(retrieveSchemaInternal(conditional, formData));
	}
	if (schemas.length) resolvedSchemas = schemas.map((s) => mergeSchemas(rest, s));
	return resolvedSchemas.flatMap((s) => retrieveSchemaInternal(s, formData));
}

export function resolveDependencies(schema: Schema, formData: Json): Schema[] {
	const { dependencies, ...remaining } = schema;
	const resolved = resolveAnyOrOneOfSchemas(remaining, formData);
	return resolved.flatMap((r) => processDependencies(dependencies, r, formData));
}

function resolveAnyOrOneOfSchemas(schema: Schema, formData: Json): Schema[] {
	const { oneOf, anyOf, ...remaining } = schema;
	const list = Array.isArray(oneOf) ? oneOf : Array.isArray(anyOf) ? anyOf : undefined;
	if (list) {
		const option = getFirstMatchingOption(formData, list);
		return [mergeSchemas(remaining, list[option])];
	}
	return [schema];
}

function processDependencies(dependencies: Json, resolvedSchema: Schema, formData: Json): Schema[] {
	let schemas = [resolvedSchema];
	for (const key in dependencies) {
		if (getIn(formData, [key]) === undefined) continue;
		if (resolvedSchema.properties && !(key in resolvedSchema.properties)) continue;
		const { [key]: dependencyValue, ...remainingDependencies } = dependencies;
		if (Array.isArray(dependencyValue)) {
			schemas[0] = withDependentProperties(resolvedSchema, dependencyValue);
		} else if (isObject(dependencyValue)) {
			schemas = withDependentSchema(resolvedSchema, key, dependencyValue, formData);
		}
		return schemas.flatMap((s) => processDependencies(remainingDependencies, s, formData));
	}
	return schemas;
}

function withDependentProperties(schema: Schema, additionallyRequired: string[]): Schema {
	const required = Array.isArray(schema.required)
		? Array.from(new Set([...schema.required, ...additionallyRequired]))
		: additionallyRequired;
	return { ...schema, required };
}

function withDependentSchema(schema: Schema, key: string, dependencyValue: Schema, formData: Json): Schema[] {
	const dependents = retrieveSchemaInternal(dependencyValue, formData);
	return dependents.flatMap((dependent) => {
		const { oneOf, ...dependentSchema } = dependent;
		schema = mergeSchemas(schema, dependentSchema);
		if (oneOf === undefined) return [schema];
		return withExactlyOneSubschema(schema, key, oneOf, formData);
	});
}

function withExactlyOneSubschema(schema: Schema, key: string, oneOf: Json[], formData: Json): Schema[] {
	const valid = oneOf.filter((sub) => {
		if (typeof sub === 'boolean' || !sub || !sub.properties) return false;
		const cond = sub.properties[key];
		if (cond) return isValid({ type: 'object', properties: { [key]: cond } }, formData);
		return false;
	});
	if (valid.length !== 1) return [schema];
	return valid.flatMap((sub) => {
		const { [key]: _omit, ...dependentProps } = sub.properties;
		const dependentSchema = { ...sub, properties: dependentProps };
		return retrieveSchemaInternal(dependentSchema, formData).map((s) => mergeSchemas(schema, s));
	});
}

/* ---------- oneOf/anyOf option matching (getFirstMatchingOption / getClosestMatchingOption) ---------- */

const JUNK_OPTION: Schema = { type: 'object', properties: { __not_really_there__: { type: 'number' } } };

export function getFirstMatchingOption(formData: Json, options: Json[]): number {
	if (formData === undefined) return 0;
	for (let i = 0; i < options.length; i++) {
		const option = options[i];
		if (isObject(option) && option.properties) {
			const requiresAnyOf = { anyOf: Object.keys(option.properties).map((k) => ({ required: [k] })) };
			let augmented: Schema;
			if (option.anyOf) {
				augmented = { ...option, allOf: [...(option.allOf ?? []), requiresAnyOf] };
			} else {
				augmented = Object.assign({}, option, requiresAnyOf);
			}
			delete augmented.required;
			if (isValid(augmented, formData)) return i;
		} else if (isValid(option, formData)) return i;
	}
	return 0;
}

function calculateIndexScore(schema: Json, formData: Json): number {
	let total = 0;
	if (!schema) return 0;
	if (isObject(schema.properties)) {
		for (const [key, value] of Object.entries(schema.properties as Record<string, Json>)) {
			const formValue = getIn(formData, [key]);
			if (typeof value === 'boolean') continue;
			if ((value.oneOf || value.anyOf) && formValue) {
				total += getClosestMatchingOption(formValue, value.oneOf ?? value.anyOf, -1);
				continue;
			}
			if (value.type === 'object') {
				if (isObject(formValue)) total += 1;
				total += calculateIndexScore(value, formValue);
				continue;
			}
			if (value.type === guessType(formValue)) {
				let s = 1;
				if (value.default) s += formValue === value.default ? 1 : -1;
				else if (value.const) s += formValue === value.const ? 1 : -1;
				total += s;
			}
		}
	} else if (typeof schema.type === 'string' && schema.type === guessType(formData)) {
		total += 1;
	}
	return total;
}

export function getClosestMatchingOption(formData: Json, options: Json[], selectedOption = -1): number {
	const valid: number[] = [];
	options.forEach((option, index) => {
		if (getFirstMatchingOption(formData, [JUNK_OPTION, option]) === 1) valid.push(index);
	});
	if (valid.length === 1) return valid[0];
	if (!valid.length) options.forEach((_o, i) => valid.push(i));
	const scores = new Set<number>();
	let best = { index: selectedOption, score: 0 };
	for (const index of valid) {
		const score = calculateIndexScore(options[index], formData);
		scores.add(score);
		if (score > best.score) best = { index, score };
	}
	if (scores.size === 1 && selectedOption >= 0) return selectedOption;
	return best.index;
}

/* ---------- select helpers (isSelect / isMultiSelect / isConstant) ---------- */

export function isConstant(schema: Json): boolean {
	return isObject(schema) && ((Array.isArray(schema.enum) && schema.enum.length === 1) || 'const' in schema);
}

export function toConstant(schema: Schema): Json {
	if (Array.isArray(schema.enum) && schema.enum.length === 1) return schema.enum[0];
	return schema.const;
}

export function isSelect(theSchema: Json): boolean {
	const schema = retrieveSchema(theSchema);
	const alt = schema.oneOf || schema.anyOf;
	if (Array.isArray(schema.enum)) return true;
	if (Array.isArray(alt)) return alt.every((a: Json) => typeof a !== 'boolean' && isConstant(a));
	return false;
}

export function isMultiSelect(schema: Json): boolean {
	if (!isObject(schema) || !schema.uniqueItems || !schema.items || typeof schema.items === 'boolean') return false;
	return isSelect(schema.items);
}

export { getSchemaType };
