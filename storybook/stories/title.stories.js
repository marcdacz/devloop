import { scenePreview } from './scene';

export default { title: 'Demo scenes/Title', render: scenePreview, args: { scene: 'title' }, argTypes: { scene: { control: false }, state: { control: false } } };

export const Result = { args: { state: 'result' } };
