import { Trans, useTranslation } from 'react-i18next';

type Tier = 'free' | 'team' | 'enterprise';

export function Dashboard({ user, tier, usage, unread, projects }: {
  user: { name: string }; tier: Tier; usage: { used: number; limit: number }; unread: number; projects: string[];
}) {
  const { t } = useTranslation('dashboard');
  return (
    <main>
      <h1>{t('title')}</h1>
      <p>
        <Trans i18nKey="common:welcome" values={{ name: user.name, count: unread }} components={{ 1: <strong /> }} />
      </p>
      <p>{t('common:items', { count: projects.length })}</p>
      <section className="plan">
        <h2>{t(`plans.${tier}.name`)}</h2>
        <p>{t(`plans.${tier}.description`)}</p>
      </section>
      <p>{t('usage', { used: usage.used, limit: usage.limit })}</p>
      <ExportButton />
      <small>{t('poweredBy')}</small>
    </main>
  );
}

function ExportButton() {
  const { t } = useTranslation('dashboard');
  const onDone = (file: string) => alert(t('export.done', { file }));
  return <button onClick={() => onDone('projects.csv')}>{t('export.button')}</button>;
}
