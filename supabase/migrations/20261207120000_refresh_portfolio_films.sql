-- Replace the portfolio list with the 2026-12-07 documentary list (docs/films-list.md).
-- Runs only while the field is still the old text, so later edits made in Settings are never overwritten.
UPDATE public.app_settings
SET data = data || jsonb_build_object('portfolio', $faii$★ QRTA - التعلم الاجتماعي الانفعالي | https://www.behance.net/gallery/226584981/QRTA | documentary, education, teachers, social emotional learning, school students, wellbeing, foundation, ngo. فيلم عن دمج التعلم الاجتماعي الانفعالي في المدارس: تدريب المعلمين والمدراء والمرشدين، وأثره على الطلاب داخل الصف.
★ رجاء Rajaa (USAID) | https://www.behance.net/gallery/206048153/Rajaa-USAID | documentary, women, livelihoods, entrepreneurship, home business, economic empowerment, usaid, ngo. قصة رجاء، تصنع الكيك من بيتها، وكيف غيّر برنامج ريادة الأعمال والإدارة المالية طريقة إدارتها لمشروعها.
Erasmus+ | https://www.behance.net/gallery/256801237/Erasmus-event | documentary style event film, youth, students, exchange, higher education, EU programme. فيلم قصير بأسلوب وثائقي من فعالية Erasmus+: طلاب ومشرفون يروون كيف غيّر التبادل الشخصية واللغة وفرص العمل.
Minecraft Education Documentary | https://www.behance.net/gallery/256292055/Minecraft-Education-Documentary | documentary, education, technology, STEM, students, climate, city challenges, learning through play. طلاب ومعلمون يستخدمون Minecraft Education ليبنوا حلولاً لتحديات عمّان مثل التصحر، بالتعلم باللعب والعمل الجماعي.
نماء - QRTA | https://www.behance.net/gallery/248817069/-QRTA | documentary series, public schools, classroom practice, teachers, governorates, education programme. سلسلة قصيرة من داخل حصص مدارس في محافظات مختلفة (علوم، رياضيات، تربية إسلامية، KG) تُظهر أساليب تعليم تفاعلية.
يوم العمال - اسطرلاب | https://www.behance.net/gallery/248490425/_ | company team film, staff appreciation, employees, workplace, labour day, corporate. أقسام الشركة تتحدث عن دور الباريستا في تجربة العميل، تكريماً لهم في يوم العمال.
الرجال تقدر Men Can | https://www.behance.net/gallery/256896647/-Men-Can | ONLY gender roles, family or engaging men programmes, documentary, gender equality, family, shared care work, engaging men, women's work. أزواج يتحدثون عن مشاركة الرجل في أعمال البيت ورعاية الأبناء، وكيف ساعد ذلك الزوجة على مشروعها وعملها.
رحلة صورة | https://www.behance.net/gallery/173895049/_ | documentary portrait, personal story, photography, awards, art, culture. فيلم وثائقي عن قصة شخصية لمصوّر فاز بجوائز عالمية.
وثائقي بني كنانة جديلة حوران | https://www.behance.net/gallery/179156911/_ | ONLY bodies working in Irbid or the north, or tourism and heritage, documentary, tourism, heritage, local development, irbid, north jordan, municipality. السياحة في لواء بني كنانة بإربد: متحف البيت الريفي، شلالات خرجا، وأمل الأهالي في تطوير المنطقة سياحياً.
ناس إربد | https://www.behance.net/gallery/249073285/_ | ONLY bodies working in or tied to Irbid, documentary series, people stories, irbid, community, oral history, small businesses, heritage. سلسلة وثائقية قصيرة عن ناس إربد وأماكنها: أصحاب المحلات والمقاهي والحرف والعائلات بأصواتهم.
عزوتي Ezwitti | https://www.behance.net/gallery/131010035/-Ezwitti | ONLY food aid, volunteering or community solidarity programmes, documentary, food relief, non-profit restaurant, volunteers, solidarity, award winning. مطعم غير ربحي يطعم من لا يملك ثمن الأكل، بمتطوعين. المركز الثاني في مسابقة الجزيرة الوثائقية 2022. فيلم قوي لكنه قديم.
Arafah | https://www.behance.net/gallery/233502359/Arafa | ad, restaurant, food, brand
Duroub With Alma | https://www.behance.net/gallery/242646259/Duroub-With-Alma | school, education, brand film
One Thousand and One Secrets | https://www.behance.net/gallery/243985595/_ | ad, brand, commercial
sadwon pharmacy | https://www.behance.net/gallery/214879873/_ | ad, pharmacy, health, brand
loccitane | https://www.behance.net/gallery/239420949/loccitane | ad, cosmetics, international brand, product
al salwa books | https://www.behance.net/gallery/252096055/_ | ad, children, books, charity, social cause
KhanZaid | https://www.behance.net/gallery/215468403/KhanZaid- | ad, restaurant, food, heritage
Duroub School | https://www.behance.net/gallery/237148893/Duroub-School | school, education, institutional film
khanzaid - Ramadan 2025 | https://www.behance.net/gallery/220753233/khanzaid-Ramadan-2025 | ad, restaurant, food, ramadan campaign
WeFlowers | https://www.behance.net/gallery/172873553/WeFlowers-Women-Perfume | ad, perfume, women, product
Em Sherif Café | https://www.behance.net/gallery/206884241/Em-Sherif-Cafe-Amman | ad, cafe, restaurant, hospitality, food
Mother's Day - Tabarak Al-Rahman | https://www.behance.net/gallery/193736153/Mothers-Day-Tabarak-Al-Rahman-Jewellery | ad, jewellery, retail, campaign
Astrolabe Matcha Campaign | https://www.behance.net/gallery/254729309/Astrolabe-Matcha-Campaign | ad, cafe, drinks, campaign
نمر نفاع | https://www.behance.net/gallery/220846511/_ | ad, cars, retail, brand
Simma | https://www.behance.net/gallery/158224307/Simma-mobile-app | ad, mobile app, tech, product$faii$::text), updated_at = now()
WHERE id = 1 AND md5(data->>'portfolio') = 'a55eccec53c076c817b61a28c0c9813d';
