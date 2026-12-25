import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { joinedText, PartnerBand } from '../../components/PartnerCard';
import { Body, Button, Card, ErrorText, H2, Loading, Screen, styles } from '../../components/ui';
import { publicApi, type PartnerBrand } from '../../lib/api';
import { useT } from '../../lib/i18n';
import { useSession } from '../../lib/session';

/**
 * Opened from a lab or hospital's join link (https://<domain>/p/SLUG, or its QR code). Works signed in or out:
 * newcomers get a private account first. Joining shows the partner's name in the app and lists its tests first;
 * it shares nothing with the partner.
 */
export default function JoinPartner() {
  const { t } = useT();
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const { token, api, signIn } = useSession();
  const [brand, setBrand] = useState<PartnerBrand | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!slug) return;
    publicApi.partnerBySlug(slug).then(setBrand).catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [slug]);

  if (error && !brand) {
    return <Screen><Card><H2>{t('This link isn’t working')}</H2><Body muted>{error}</Body></Card></Screen>;
  }
  if (!brand) return <Screen><Loading /></Screen>;

  const join = async () => {
    setBusy(true);
    setError(null);
    try {
      if (token) {
        await api.joinPartner(brand.slug);
      } else {
        const account = await publicApi.createAccount();
        await publicApi.joinPartnerAs(account.token, brand.slug);
        await signIn(account.token);
      }
      router.replace('/add-history');
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <PartnerBand brand={brand} />
      <Card>
        <H2>{t('Your family’s health, in one place')}</H2>
        <Body>{joinedText(t, brand)}</Body>
        <Body muted>
          {t('Add reports and prescriptions by photo, and what you know about your family. You’ll see which check-ups your family history calls for, and when.')}
        </Body>
        <Body muted>
          {t('Your record is yours: it’s encrypted, never sold, and {name} sees nothing about your health unless you book a test with them or choose to share.',
             { name: brand.display_name })}
        </Body>
        <ErrorText>{error}</ErrorText>
        <View style={styles.row}>
          <Button title={token ? t('Continue') : t('Get started')} variant="primary" busy={busy} onPress={join} />
        </View>
      </Card>
    </Screen>
  );
}
