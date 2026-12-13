import {useTranslations} from 'next-intl';

export default function Home({city, count}: {city: string; count: number}) {
  const t = useTranslations('home');
  const b = useTranslations('booking');
  return (
    <main>
      <h1>{t('title')}</h1>
      <input placeholder={t('search', {city})} />
      <p>{t('results', {count})}</p>
      <button>{b('cancel')}</button>
      <p>{b('reminder')}</p>
    </main>
  );
}
