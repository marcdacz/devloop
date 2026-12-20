export default {
  stories: ['../stories/**/*.stories.js'],
  framework: '@storybook/html-vite',
  staticDirs: [
    { from: '../compat', to: '/compat' },
    { from: '../public/dark', to: '/demo-fixture/dark' },
    { from: '../public/light', to: '/demo-fixture/light' },
  ],
};
