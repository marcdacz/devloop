import { scenePreview } from './scene';

export default { title: 'Demo scenes/Closing', render: scenePreview, args: { scene: 'closing' }, argTypes: { scene: { control: false }, state: { control: false } } };

export const Result = { args: { state: 'result' } };
