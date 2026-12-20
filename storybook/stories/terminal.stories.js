import { scenePreview } from './scene';

export default { title: 'Demo scenes/Terminal', render: scenePreview, args: { scene: 'terminal-check' }, argTypes: { scene: { control: false }, state: { control: false } } };

export const Input = { args: { state: 'input' } };
export const Result = { args: { state: 'result' } };
