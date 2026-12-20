import { scenePreview } from './scene';

export default { title: 'Demo scenes/API', render: scenePreview, args: { scene: 'api-check' }, argTypes: { scene: { control: false }, state: { control: false } } };

export const Input = { args: { state: 'input' } };
export const Result = { args: { state: 'result' } };
