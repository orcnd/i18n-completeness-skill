import {useTranslations} from 'next-intl';

export function Footer() {
  const t = useTranslations('footer');
  return (
    <footer>
      <p>{t('copyright', {year: new Date().getFullYear()})}</p>
      <a href="/privacy">{t('privacy')}</a>
      <a href="/terms">{t('terms')}</a>
    </footer>
  );
}
