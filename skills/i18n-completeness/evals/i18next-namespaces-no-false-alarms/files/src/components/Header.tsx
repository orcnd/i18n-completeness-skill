import { useTranslation } from 'react-i18next';

export function Header() {
  const { t } = useTranslation('common');
  return (
    <header>
      <span className="logo">{t('brand')}</span>
      <a href="/dashboard">{t('nav.dashboard')}</a>
      <a href="/billing">{t('nav.billing')}</a>
      <button>{t('nav.logout')}</button>
    </header>
  );
}
