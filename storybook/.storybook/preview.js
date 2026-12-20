import './preview.css';
export default {
  globalTypes: { theme: { description: 'Scene theme', toolbar: { title: 'Theme', icon: 'paintbrush', items: [ 'dark', 'light' ], dynamicTitle: true } } },
  initialGlobals: { theme: 'dark' },
  parameters: { layout: 'fullscreen', options: { storySort: { order: ['Demo scenes', ['Title', 'Agenda', 'Terminal', 'Terminal long output', 'API', 'API long body', 'Browser', 'Diff', 'Closing']] } } },
};
