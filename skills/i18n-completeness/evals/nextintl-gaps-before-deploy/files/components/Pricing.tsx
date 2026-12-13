import {getTranslations} from 'next-intl/server';

export async function Pricing({price, seats}: {price: string; seats: number}) {
  const t = await getTranslations('pricing');
  return (
    <section>
      <h2>{t('title')}</h2>
      <p>{t('perMonth', {price})}</p>
      <p>{t('seats', {count: seats})}</p>
      <a href="/contact">{t('contactSales')}</a>
    </section>
  );
}
