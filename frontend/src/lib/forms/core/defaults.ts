/**
 * Port of @rjsf/utils 6.5 `getDefaultFormState` (what RJSF's Form does when it opens and on every change).
 * Defaults to RJSF's default `experimental_defaultFormStateBehavior`; a subset of that object can be passed.
 */
import { getClosestMatchingOption, isConstant, isMultiSelect, isSelect, resolveDependencies, retrieveSchema } from './retrieve';
import { deepEqual, getIn, getSchemaType, isEmpty, isObject, mergeObjects, mergeSchemas, type Json, type Schema } from './utils';

export interface DefaultsBehavior {
	/** RJSF default: 'always'. 'skipOneOf' stops a `oneOf` select from pre-selecting its first option. */
	constAsDefaults?: 'always' | 'skipOneOf' | 'never';
	/** RJSF default: 'populateAllDefaults'. */
	emptyObjectFields?: 'populateAllDefaults' | 'populateRequiredDefaults' | 'skipEmptyDefaults' | 'skipDefaults';
	/** RJSF default: { populate: 'all' }. */
	arrayMinItems?: { populate?: 'all' | 'requiredOnly' | 'never'; mergeExtraDefaults?: boolean };
	/** RJSF default: 'useFormDataIfPresent'. */
	mergeDefaultsIntoFormData?: 'useFormDataIfPresent' | 'useDefaultIfFormDataUndefined';
}

const PRIMITIVE_TYPES = ['string', 'number', 'integer', 'boolean', 'null'];

interface Props {
	parentDefaults?: Json;
	rawFormData?: Json;
	includeUndefinedValues?: boolean | 'excludeObjectChildren';
	behavior?: DefaultsBehavior;
	required?: boolean;
	requiredAsRoot?: boolean;
	shouldMergeDefaultsIntoFormData?: boolean;
}

function computeDefaultBasedOnSchemaTypeAndDefaults(schema: Schema, computed: Json): Json {
	const { default: schemaDefault, type } = schema;
	const nullDefault = Array.isArray(type) && type.includes('null') && isEmpty(computed) && schemaDefault === null;
	return nullDefault ? null : computed;
}

function maybeAddDefaultToObject(
	obj: Record<string, Json>,
	key: string,
	computedDefault: Json,
	includeUndefinedValues: boolean | 'excludeObjectChildren',
	isParentRequired: boolean | undefined,
	requiredFields: string[] = [],
	behavior: DefaultsBehavior = {},
	isConst = false,
	isNullType = false
) {
	const { emptyObjectFields = 'populateAllDefaults' } = behavior;
	if (includeUndefinedValues === true || isConst) {
		obj[key] = computedDefault;
	} else if (includeUndefinedValues === 'excludeObjectChildren') {
		if ((isNullType && computedDefault !== undefined) || !isObject(computedDefault) || !isEmpty(computedDefault)) {
			obj[key] = computedDefault;
		}
	} else if (emptyObjectFields !== 'skipDefaults') {
		const selfOrParentRequired = isParentRequired === undefined ? requiredFields.includes(key) : isParentRequired;
		if (isObject(computedDefault)) {
			if (emptyObjectFields === 'skipEmptyDefaults') {
				if (!isEmpty(computedDefault)) obj[key] = computedDefault;
			} else if (
				(!isEmpty(computedDefault) || requiredFields.includes(key)) &&
				(selfOrParentRequired || emptyObjectFields !== 'populateRequiredDefaults')
			) {
				obj[key] = computedDefault;
			}
		} else if (
			computedDefault !== undefined &&
			(emptyObjectFields === 'populateAllDefaults' ||
				emptyObjectFields === 'skipEmptyDefaults' ||
				(selfOrParentRequired && requiredFields.includes(key)))
		) {
			obj[key] = computedDefault;
		}
	}
}

export function computeDefaults(rawSchema: Json, props: Props = {}): Json {
	const {
		parentDefaults,
		rawFormData,
		includeUndefinedValues = false,
		behavior,
		required,
		shouldMergeDefaultsIntoFormData = false
	} = props;
	const formData: Json = isObject(rawFormData) ? rawFormData : {};
	const schema: Schema = isObject(rawSchema) ? rawSchema : {};
	let defaults: Json = parentDefaults;
	let schemaToCompute: Schema | null = null;
	let behaviorToCompute = behavior;

	if (schema.const !== undefined && behavior?.constAsDefaults !== 'never') {
		defaults = schema.const;
	} else if (isObject(defaults) && isObject(schema.default) && !schema.anyOf && !schema.oneOf && !schema.$ref) {
		defaults = mergeObjects(defaults, schema.default);
	} else if ('default' in schema && !schema.anyOf && !schema.oneOf && !schema.$ref) {
		defaults = schema.default;
	} else if ('dependencies' in schema) {
		const defaultFormData = {
			...getDefaultBasedOnSchemaType(schema, props, defaults),
			...formData
		};
		schemaToCompute = resolveDependencies(schema, defaultFormData)[0];
	} else if (Array.isArray(schema.items) && schema.items.length > 0 && schema.items.every((x: Json) => isObject(x))) {
		defaults = schema.items.map((itemSchema: Schema, idx: number) =>
			computeDefaults(itemSchema, {
				includeUndefinedValues,
				behavior,
				parentDefaults: Array.isArray(parentDefaults) ? parentDefaults[idx] : undefined,
				rawFormData: formData,
				required,
				shouldMergeDefaultsIntoFormData
			})
		);
	} else if ('oneOf' in schema) {
		const { oneOf, ...remaining } = schema;
		if (!oneOf.length) return undefined;
		const { type = 'null' } = remaining;
		if (!Array.isArray(type) && PRIMITIVE_TYPES.includes(type) && behaviorToCompute?.constAsDefaults === 'skipOneOf') {
			behaviorToCompute = { ...behaviorToCompute, constAsDefaults: 'never' };
		}
		schemaToCompute = oneOf[getClosestMatchingOption(rawFormData ?? schema.default, oneOf, 0)];
		schemaToCompute = mergeSchemas(remaining, schemaToCompute ?? {});
	} else if ('anyOf' in schema) {
		const { anyOf, ...remaining } = schema;
		if (!anyOf.length) return undefined;
		schemaToCompute = anyOf[getClosestMatchingOption(rawFormData ?? schema.default, anyOf, 0)];
		schemaToCompute = mergeSchemas(remaining, schemaToCompute ?? {});
	}

	if (schemaToCompute) {
		return computeDefaults(schemaToCompute, {
			includeUndefinedValues,
			behavior: behaviorToCompute,
			parentDefaults: defaults,
			rawFormData: rawFormData ?? formData,
			required,
			shouldMergeDefaultsIntoFormData
		});
	}

	if (defaults === undefined) defaults = schema.default;

	const byType = getDefaultBasedOnSchemaType(schema, props, defaults);
	let result = byType ?? defaults;

	if (shouldMergeDefaultsIntoFormData) {
		const mergeExtraDefaults = behavior?.arrayMinItems?.mergeExtraDefaults;
		const matching = ensureFormDataMatchingSchema(schema, rawFormData, behavior);
		if (!isObject(rawFormData) || 'allOf' in schema) {
			result = mergeDefaultsWithFormData(result, matching, mergeExtraDefaults, true);
		}
	}
	return result;
}

function optionValues(schema: Schema): Json[] | undefined {
	if (Array.isArray(schema.enum)) return schema.enum;
	const alt = schema.anyOf ?? schema.oneOf;
	if (Array.isArray(alt)) {
		return alt.map((a: Json) => (isObject(a) ? (Array.isArray(a.enum) && a.enum.length === 1 ? a.enum[0] : a.const) : undefined));
	}
	return undefined;
}

function ensureFormDataMatchingSchema(schema: Schema, formData: Json, behavior?: DefaultsBehavior): Json {
	const selectField = !isConstant(schema) && isSelect(schema);
	let valid = formData;
	if (selectField) {
		const options = optionValues(schema);
		valid = options?.some((o) => deepEqual(o, formData)) ? formData : undefined;
	}
	if (schema.const && behavior?.constAsDefaults === 'always') valid = schema.const;
	return valid;
}

function getObjectDefaults(rawSchema: Schema, props: Props, defaults: Json): Json {
	const { rawFormData, includeUndefinedValues = false, behavior, required, shouldMergeDefaultsIntoFormData } = props;
	const formData: Json = isObject(rawFormData) ? rawFormData : {};
	const schema = rawSchema;
	const shouldRetrieve = behavior?.emptyObjectFields !== 'skipEmptyDefaults' && 'if' in schema;
	const retrieved = shouldRetrieve ? retrieveSchema(schema, formData) : schema;
	const parentConst = retrieved.const;
	const out: Record<string, Json> = {};
	for (const key of Object.keys(retrieved.properties || {})) {
		const propertySchema: Schema = getIn(retrieved, ['properties', key]) ?? {};
		const hasParentConst = isObject(parentConst) && parentConst[key] !== undefined;
		const hasConst =
			((isObject(propertySchema) && 'const' in propertySchema) || hasParentConst) &&
			behavior?.constAsDefaults !== 'never';
		const computed = computeDefaults(propertySchema, {
			behavior,
			includeUndefinedValues: includeUndefinedValues === true,
			parentDefaults: getIn(defaults, [key]),
			rawFormData: getIn(formData, [key]),
			required: retrieved.required?.includes(key),
			shouldMergeDefaultsIntoFormData
		});
		maybeAddDefaultToObject(
			out,
			key,
			computed,
			includeUndefinedValues,
			required,
			retrieved.required,
			behavior,
			hasConst,
			propertySchema?.type === 'null'
		);
	}
	return computeDefaultBasedOnSchemaTypeAndDefaults(rawSchema, out);
}

function getArrayDefaults(rawSchema: Schema, props: Props, defaults: Json): Json {
	const { rawFormData, behavior, required, requiredAsRoot = false, shouldMergeDefaultsIntoFormData } = props;
	const schema = rawSchema;
	const { populate, mergeExtraDefaults: arrayMergeExtraDefaults } = behavior?.arrayMinItems ?? {};
	const neverPopulate = populate === 'never';
	const ignoreMinItems = populate === 'requiredOnly';
	const isPopulateAll = populate === 'all' || (!neverPopulate && !ignoreMinItems);
	const emptyDefault = behavior?.emptyObjectFields === 'skipEmptyDefaults' ? undefined : [];
	const itemSchemaAt = (idx: number): Schema => {
		if (idx >= 0 && Array.isArray(schema.items) && idx < schema.items.length) return schema.items[idx];
		if (idx < 0 && isObject(schema.items)) return schema.items;
		if (isObject(schema.additionalItems)) return schema.additionalItems;
		return {};
	};

	if (Array.isArray(defaults)) {
		defaults = defaults.map((item, idx) =>
			computeDefaults(itemSchemaAt(idx), {
				behavior,
				parentDefaults: item,
				rawFormData: Array.isArray(rawFormData) ? rawFormData[idx] : undefined,
				required,
				shouldMergeDefaultsIntoFormData
			})
		);
	}
	if (Array.isArray(rawFormData)) {
		const itemSchema = isObject(schema.items) ? schema.items : {};
		if (neverPopulate) {
			defaults = rawFormData;
		} else {
			const itemDefaults = rawFormData.map((item, idx) =>
				computeDefaults(itemSchema, {
					behavior,
					rawFormData: item,
					parentDefaults: getIn(defaults, [idx]),
					required,
					shouldMergeDefaultsIntoFormData
				})
			);
			const mergeExtra = ((ignoreMinItems && required) || isPopulateAll) && arrayMergeExtraDefaults;
			defaults = mergeDefaultsWithFormData(defaults, itemDefaults, mergeExtra);
		}
	}
	const hasConst = isObject(schema) && 'const' in schema && behavior?.constAsDefaults !== 'never';
	if (!hasConst) {
		if (neverPopulate) return defaults ?? emptyDefault;
		if (ignoreMinItems && !required) return defaults ? defaults : undefined;
	}
	let arrayDefault: Json;
	const defaultsLength = Array.isArray(defaults) ? defaults.length : 0;
	if (!schema.minItems || isMultiSelect(schema) || schema.minItems <= defaultsLength) {
		arrayDefault = defaults || (!required && !requiredAsRoot) ? defaults : emptyDefault;
	} else {
		const entries: Json[] = defaults || [];
		const filler = Array.isArray(schema.items)
			? isObject(schema.additionalItems)
				? schema.additionalItems
				: {}
			: isObject(schema.items)
				? schema.items
				: {};
		const fillers = Array.from({ length: schema.minItems - defaultsLength }, () =>
			computeDefaults(filler, { parentDefaults: filler.default, behavior, required, shouldMergeDefaultsIntoFormData })
		);
		arrayDefault = entries.concat(fillers);
	}
	return computeDefaultBasedOnSchemaTypeAndDefaults(rawSchema, arrayDefault);
}

function getDefaultBasedOnSchemaType(rawSchema: Schema, props: Props, defaults: Json): Json {
	switch (getSchemaType(rawSchema)) {
		case 'object':
			return getObjectDefaults(rawSchema, props, defaults);
		case 'array':
			return getArrayDefaults(rawSchema, props, defaults);
	}
	return undefined;
}

/** Port of RJSF `mergeDefaultsWithFormData`. */
export function mergeDefaultsWithFormData(
	defaults: Json,
	formData: Json,
	mergeExtraArrayDefaults = false,
	defaultSupercedesUndefined = false,
	overrideFormDataWithDefaults = false
): Json {
	if (Array.isArray(formData)) {
		const defaultsArray = Array.isArray(defaults) ? defaults : [];
		const overrideArray = overrideFormDataWithDefaults ? defaultsArray : formData;
		const opposite = overrideFormDataWithDefaults ? formData : defaultsArray;
		const mapped = overrideArray.map((value: Json, idx: number) => {
			if (opposite[idx] !== undefined) {
				return mergeDefaultsWithFormData(
					defaultsArray[idx],
					formData[idx],
					mergeExtraArrayDefaults,
					defaultSupercedesUndefined,
					overrideFormDataWithDefaults
				);
			}
			return value;
		});
		if ((mergeExtraArrayDefaults || overrideFormDataWithDefaults) && mapped.length < opposite.length) {
			mapped.push(...opposite.slice(mapped.length));
		}
		return mapped;
	}
	if (isObject(formData)) {
		const acc: Record<string, Json> = Object.assign({}, defaults);
		for (const key of Object.keys(formData)) {
			const keyValue = formData[key];
			const existsInDefaults = isObject(defaults) && key in defaults;
			const existsInFormData = key in formData;
			const keyDefault = getIn(defaults, [key]) ?? {};
			const defaultIsNested = existsInDefaults && Object.entries(keyDefault).some(([, v]) => isObject(v));
			const keyDefaultIsObject = existsInDefaults && isObject(getIn(defaults, [key]));
			const hasFormDataObject = existsInFormData && isObject(keyValue);
			if (keyDefaultIsObject && hasFormDataObject && !defaultIsNested) {
				acc[key] = { ...getIn(defaults, [key]), ...keyValue };
				continue;
			}
			acc[key] = mergeDefaultsWithFormData(
				getIn(defaults, [key]),
				keyValue,
				mergeExtraArrayDefaults,
				defaultSupercedesUndefined,
				overrideFormDataWithDefaults && (existsInDefaults || !existsInFormData)
			);
		}
		return acc;
	}
	if (
		(defaultSupercedesUndefined &&
			((defaults !== undefined && formData == null) || (typeof formData === 'number' && isNaN(formData)))) ||
		(overrideFormDataWithDefaults && formData != null)
	) {
		return defaults;
	}
	return formData;
}

/**
 * RJSF `getDefaultFormState(schema, formData)`: fills `default`/`const` values (and nested objects/arrays) the
 * way RJSF does when a form opens. Existing values in formData are kept.
 */
export function getDefaultFormState(theSchema: Json, formData?: Json, behavior?: DefaultsBehavior): Json {
	if (!isObject(theSchema)) throw new Error('Invalid schema: ' + theSchema);
	const schema = retrieveSchema(theSchema, formData);
	const defaults = computeDefaults(schema, {
		behavior,
		rawFormData: formData,
		shouldMergeDefaultsIntoFormData: true,
		requiredAsRoot: true
	});
	if (schema.type !== 'object' && isObject(schema.default)) {
		return { ...defaults, ...formData };
	}
	if (isObject(formData) || Array.isArray(formData)) {
		const supercedes = behavior?.mergeDefaultsIntoFormData === 'useDefaultIfFormDataUndefined';
		return mergeDefaultsWithFormData(defaults, formData, true, supercedes, true);
	}
	return defaults;
}
