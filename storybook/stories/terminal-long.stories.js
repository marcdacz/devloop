import { scenePreview } from './scene';
export default { title: 'Demo scenes/Terminal long output', render: scenePreview, args: { scene: 'terminal-long' }, argTypes: { scene: { control: false }, state: { control: false } } };
export const Overview = { args: { state: 'overview' } };
export const Focus = { args: { state: 'focus' } };
