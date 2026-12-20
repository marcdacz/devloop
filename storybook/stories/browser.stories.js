import { scenePreview } from './scene';

export default { title: 'Demo scenes/Browser', render: scenePreview, args: { scene: 'browser-check' }, argTypes: { scene: { control: false }, state: { control: false } } };

export const Input = { args: { state: 'input' } };
export const Action = { args: { state: 'action' } };
export const Result = { args: { state: 'result' } };
