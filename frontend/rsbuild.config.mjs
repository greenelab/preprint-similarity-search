import { defineConfig } from '@rsbuild/core';
import { pluginReact } from '@rsbuild/plugin-react';
import { pluginSvgr } from '@rsbuild/plugin-svgr';

// Only these public strings may be interpolated into the client.
const keys = ['TITLE', 'DESCRIPTION'];
const env = Object.fromEntries(keys.map(key => {
  const name = 'REACT_APP_' + key;
  return [name, process.env[name] || ''];
}));

export default defineConfig({
  plugins: [pluginReact(), pluginSvgr({ mixedImport: true })],
  source: {
    define: Object.fromEntries(Object.entries(env).map(([name, value]) =>
      ['process.env.' + name, JSON.stringify(value)]
    )),
  },
  server: { publicDir: { name: 'public', globOptions: { ignore: ['**/index.html'] } } },
  html: { favicon: './public/icons/favicon-512x512.png', template: './public/index.html', templateParameters: env },
  output: { distPath: { root: 'build' }, assetPrefix: './' },
});
