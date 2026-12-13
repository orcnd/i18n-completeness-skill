import {useTranslations} from 'next-intl';

export function Hero() {
  const t = useTranslations('hero');
  return (
    <section className="hero">
      {/* small pill above the headline announcing the new AI translation feature */}
      <span className="badge">{t('badge')}</span>
      <h1>{t('title')}</h1>
      <p>{t('subtitle')}</p>
      <a className="btn" href="/signup">{t('cta')}</a>
      <a className="btn-secondary" href="/demo">{t('secondaryCta')}</a>
    </section>
  );
}
