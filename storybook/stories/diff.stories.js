import { scenePreview } from './scene';

export default { title: 'Demo scenes/Diff', render: scenePreview, args: { scene: 'diff-check' }, argTypes: { scene: { control: false }, state: { control: false } } };
export const Before = { args: { state: 'input' } };
export const After = { args: { state: 'result' } };
