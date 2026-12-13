import {useTranslations, useFormatter} from 'next-intl';

export function Account({lastLogin}: {lastLogin: Date}) {
  const t = useTranslations('account');
  const format = useFormatter();
  return (
    <section>
      <h1>{t('title')}</h1>
      <p>{t('lastLogin', {date: format.dateTime(lastLogin, {dateStyle: 'medium'})})}</p>
      <p className="warning">{t('deleteWarning')}</p>
    </section>
  );
}
