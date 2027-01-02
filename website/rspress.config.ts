import { readFileSync } from 'node:fs';
import path from 'node:path';
import { defineConfig } from '@rspress/core';

import { changelogPage } from './plugins/changelog.ts';
import { fillIn } from './plugins/fill-in.ts';

const here = import.meta.dirname;
const ORIGIN = 'https://python-mobile.github.io';
const GITHUB = 'https://github.com/unofficialmohit/python-mobile';

/** The versions come from the file that the whole repository uses, so a release updates the website too. */
const versions = readFileSync(path.join(here, '../versions.toml'), 'utf8');
function versionOf(table: string): string {
  const match = versions.match(new RegExp(`^\\[${table}\\]\\n(?:.+\\n)*?version = "(.+)"`, 'm'));
  if (!match) throw new Error(`versions.toml has no version in [${table}].`);
  return match[1]!;
}
const library = versionOf('library');

export default defineConfig({
  root: path.join(here, 'docs'),
  outDir: path.join(here, 'build'),
  title: 'python-mobile',
  description: 'Real CPython inside iOS, Android and React Native apps, with packages from PyPI.',
  icon: '/favicon.svg',
  logo: { light: '/logo.svg', dark: '/logo-dark.svg' },
  logoText: 'python-mobile',
  // for the home screen of a phone; browsers that can't show an SVG look for favicon.ico by themselves
  head: [
    ['link', { rel: 'apple-touch-icon', href: '/apple-touch-icon.png' }],
    ['link', { rel: 'manifest', href: '/site.webmanifest' }],
  ],
  siteOrigin: ORIGIN,
  lang: 'en',
  llms: true,
  sitemap: true,
  route: { cleanUrls: true },
  globalStyles: path.join(here, 'theme/styles/index.css'),
  plugins: [
    changelogPage(path.join(here, '../CHANGELOG.md')),
    fillIn({
      VERSION: library,
      SERIES: library.split('.').slice(0, 2).join('.'),
      PYTHON: versionOf('cpython'),
    }),
  ],
  markdown: { link: { checkDeadLinks: true } },
  themeConfig: {
    enableScrollToTop: true,
    socialLinks: [{ icon: 'github', mode: 'link', content: GITHUB }],
    editLink: { docRepoBaseUrl: `${GITHUB}/tree/main/website/docs` },
    nav: [
      { text: 'Guide', link: '/guide/introduction', activeMatch: '^/guide/' },
      { text: 'React Native', link: '/react-native/', activeMatch: '^/react-native/' },
      { text: 'Reference', link: '/reference/swift', activeMatch: '^/reference/' },
      { text: 'Changelog', link: '/changelog', activeMatch: '^/changelog' },
    ],
    sidebar: {
      '/guide/': [
        {
          text: 'Getting started',
          items: [
            { text: 'Introduction', link: '/guide/introduction' },
            { text: 'Install on iOS', link: '/guide/ios' },
            { text: 'Install on Android', link: '/guide/android' },
          ],
        },
        {
          text: 'Using Python',
          items: [
            { text: 'Your Python code', link: '/guide/python-code' },
            { text: 'Calling Python', link: '/guide/calling-python' },
            { text: 'Packages from PyPI', link: '/guide/packages' },
            { text: 'Crawling with Scrapy', link: '/guide/scrapy' },
            { text: 'Run a server', link: '/guide/server' },
            { text: 'A smaller app', link: '/guide/app-size' },
          ],
        },
        {
          text: 'Good to know',
          items: [
            { text: 'Limits of a phone', link: '/guide/limits' },
            { text: 'Troubleshooting', link: '/guide/troubleshooting' },
            { text: 'Versions and updates', link: '/guide/versions' },
          ],
        },
      ],
      '/reference/': [
        {
          text: 'Languages',
          items: [
            { text: 'Swift', link: '/reference/swift' },
            { text: 'Kotlin', link: '/reference/kotlin' },
            { text: 'TypeScript', link: '/react-native/api' },
            { text: 'Python', link: '/reference/python' },
          ],
        },
        {
          text: 'Tools',
          items: [
            { text: 'Gradle plugin', link: '/reference/gradle-plugin' },
            { text: 'python-mobile command', link: '/reference/command-line' },
            { text: 'Compiled packages', link: '/reference/compiled-packages' },
          ],
        },
      ],
      '/react-native/': [
        {
          text: 'Getting started',
          items: [
            { text: 'Introduction', link: '/react-native/' },
            { text: 'Quick start', link: '/react-native/quick-start' },
          ],
        },
        {
          text: 'Using Python',
          items: [
            { text: 'Your Python code', link: '/react-native/python-code' },
            { text: 'Calling Python', link: '/react-native/calling-python' },
            { text: 'Packages from PyPI', link: '/react-native/packages' },
          ],
        },
        {
          text: 'Setup',
          items: [
            { text: 'Swift Package Manager', link: '/react-native/swift-package-manager' },
            { text: 'Settings and downloads', link: '/react-native/settings' },
            { text: 'Troubleshooting', link: '/react-native/troubleshooting' },
          ],
        },
        { text: 'Reference', items: [{ text: 'TypeScript API', link: '/react-native/api' }] },
      ],
    },
  },
});
