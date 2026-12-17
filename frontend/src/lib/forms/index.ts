export { default as JsonForm } from './components/JsonForm.svelte';
export { toSubmitData, applyDefaults, unknownRequiredFields, fillNullFields } from './core/submit';
export { omitExtraData } from './core/omit';
export { getDefaultFormState, type DefaultsBehavior } from './core/defaults';
export { retrieveSchema } from './core/retrieve';
export { fieldInfo, registerWidget, type Display } from './core/ui';
export type { WidgetProps } from './components/context';
export type { Schema, UiSchema, ErrorSchema } from './core/utils';
