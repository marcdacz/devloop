import { scenePreview } from './scene';
export default { title: 'Demo scenes/API long body', render: scenePreview, args: { scene: 'api-long' }, argTypes: { scene: { control: false }, state: { control: false } } };
export const Overview = { args: { state: 'overview' } };
export const Focus = { args: { state: 'focus' } };
