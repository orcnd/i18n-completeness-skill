import {getRequestConfig} from 'next-intl/server';

export const locales = ['en', 'tr', 'de', 'ar', 'ja'] as const;

export default getRequestConfig(async ({locale}) => ({
  messages: (await import(`./messages/${locale}.json`)).default
}));
