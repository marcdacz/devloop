import { scenePreview } from './scene';

export default { title: 'Demo scenes/Agenda', render: scenePreview, args: { scene: 'agenda' }, argTypes: { scene: { control: false }, state: { control: false } } };

export const Result = { args: { state: 'result' } };
