> 🗄️ **원문 보관본** (9/24 [[46.0-개요]]로 이관) — 기준 문서는 [[28.2-로직]]

> 대상: 최민 (개발자 리드)
> 작성일: 2026-09-21
> 참고: [[72-dashboard-spec]] · [[73-functional-spec-all-tabs]] · [[44-kpi-definitions]]
> 성격: 홈 탭 스타일 변경 제안 (Claude 작성 초안). MAUI 저장소를 확인하지 못한 상태라 파일명·클래스명은 예시이고, 실제 구조에 맞게 조정이 필요합니다.

---

## 1. 목적

현재 홈 탭(캡처 기준: KPI 카드 5개, 최근 14일 매출 추이, 카테고리별 재고 현황)의 **구성은 그대로 두고**, 검정 배경 + 그라디언트 스타일로 통일하는 것입니다. 기능 추가는 없고 스타일과 차트 데이터 가공만 바뀝니다.

### 바꾸는 것
- 배경: 검정 + 핑크/보라 글로우
- 카드·패널: 반투명 그라디언트 + 얇은 테두리
- KPI 값: 값은 흰색, 단위만 핑크
- 사이드바 활성 메뉴: 핑크 그라디언트
- 매출 추이 차트: 일 단위 집계 + 면적 그라디언트 (아래 4절)
- 재고 현황 차트: 핑크 그라디언트 막대

### 바꾸지 않는 것
- 사이드바 메뉴 5개와 순서 (홈 / 협업 허브 / 승인이력 / 예측대조 / 데이터 조회)
- KPI 5개의 종류와 순서 (이번 달 매출 / 재고 회전율 / 반품율 / 평균 주문금액 / 재구매율)
- 차트 2개의 제목과 세로 배치
- 브랜드 핑크 계열 색

### 선택 추가 (필요 없으면 생략)
- KPI 카드 아래 전월 대비 증감 한 줄 (재구매율은 기존 "표본 기준 추정치" 유지)
- 차트 터치/호버 시 툴팁

---

## 2. 디자인 토큰

| 토큰 | 값 |
| --- | --- |
| 배경 | `#0A0A0E` |
| 글로우 (우상단) | 핑크 `#F33283` 알파 30% |
| 글로우 (좌하단) | 보라 `#7C3AED` 알파 24% |
| 카드 그라디언트 | 흰색 8% → 1.5% (좌상단 → 우하단) |
| 카드 테두리 | 흰색 9%, 두께 1 |
| 모서리 | 카드 14 / 차트 패널 16 |
| 텍스트 | 주 `#FFFFFF` / 보조 흰색 60% / 흐림 흰색 50% |
| 강조 | `#F33283` (주), `#FF80B4` (hover, 단위), `#FFADD7` (soft) |
| 상태색 | 좋음 `#4ADE80` / 나쁨 `#FF6B6B` / 주의 `#EF9F27` |
| 차트 격자선 | 흰색 7% |

---

## 3. MAUI XAML

### 3-1. 리소스 (`Resources/Styles/DarkTheme.xaml` 신규, `App.xaml` MergedDictionaries에 추가)

```xml
<ResourceDictionary xmlns="http://schemas.microsoft.com/dotnet/2021/maui"
                    xmlns:x="http://schemas.microsoft.com/winfx/2009/xaml">
  <Color x:Key="BgBase">#0A0A0E</Color>
  <Color x:Key="GlowPink">#4DF33283</Color>
  <Color x:Key="GlowViolet">#3D7C3AED</Color>
  <Color x:Key="Transparent0">#00000000</Color>
  <Color x:Key="Accent">#F33283</Color>
  <Color x:Key="AccentHover">#FF80B4</Color>
  <Color x:Key="AccentSoft">#FFADD7</Color>
  <Color x:Key="CardTop">#14FFFFFF</Color>
  <Color x:Key="CardBottom">#04FFFFFF</Color>
  <Color x:Key="CardStroke">#17FFFFFF</Color>
  <Color x:Key="TextMuted">#99FFFFFF</Color>
  <Color x:Key="TextFaint">#80FFFFFF</Color>
  <Color x:Key="Good">#4ADE80</Color>
  <Color x:Key="Bad">#FF6B6B</Color>

  <LinearGradientBrush x:Key="CardBrush" StartPoint="0.2,0" EndPoint="0.8,1">
    <GradientStop Color="{StaticResource CardTop}" Offset="0"/>
    <GradientStop Color="{StaticResource CardBottom}" Offset="1"/>
  </LinearGradientBrush>

  <LinearGradientBrush x:Key="NavActiveBrush" StartPoint="0,0" EndPoint="1,0">
    <GradientStop Color="#61F33283" Offset="0"/>
    <GradientStop Color="#12F33283" Offset="1"/>
  </LinearGradientBrush>

  <Style x:Key="Card" TargetType="Border">
    <Setter Property="Background" Value="{StaticResource CardBrush}"/>
    <Setter Property="Stroke" Value="{StaticResource CardStroke}"/>
    <Setter Property="StrokeThickness" Value="1"/>
    <Setter Property="StrokeShape" Value="RoundRectangle 14"/>
    <Setter Property="Padding" Value="12,11"/>
  </Style>
</ResourceDictionary>
```

알파 16진 변환: 8% = `14`, 1.5% = `04`, 9% = `17`, 60% = `99`, 50% = `80`, 핑크 30% = `4D`, 보라 24% = `3D`. MAUI 색은 `#AARRGGBB` 순서입니다.

### 3-2. 페이지 배경 (홈 페이지 루트 Grid의 배경만 교체)

```xml
<Grid BackgroundColor="{StaticResource BgBase}">
  <BoxView InputTransparent="True">
    <BoxView.Background>
      <RadialGradientBrush Center="1,0" Radius="0.8">
        <GradientStop Color="{StaticResource GlowPink}" Offset="0"/>
        <GradientStop Color="{StaticResource Transparent0}" Offset="1"/>
      </RadialGradientBrush>
    </BoxView.Background>
  </BoxView>
  <BoxView InputTransparent="True">
    <BoxView.Background>
      <RadialGradientBrush Center="0,1" Radius="0.8">
        <GradientStop Color="{StaticResource GlowViolet}" Offset="0"/>
        <GradientStop Color="{StaticResource Transparent0}" Offset="1"/>
      </RadialGradientBrush>
    </BoxView.Background>
  </BoxView>

  <!-- 기존 콘텐츠 -->
</Grid>
```

### 3-3. KPI 카드 (기존 카드 5개의 컨테이너와 텍스트 스타일만 교체)

```xml
<Border Style="{StaticResource Card}">
  <VerticalStackLayout Spacing="3">
    <Label Text="{Binding Label}" FontSize="12" TextColor="{StaticResource TextMuted}"/>
    <Label>
      <Label.FormattedText>
        <FormattedString>
          <Span Text="{Binding Value}" FontSize="22" FontAttributes="Bold" TextColor="White"/>
          <Span Text="{Binding Unit}" FontSize="12" TextColor="{StaticResource AccentHover}"/>
        </FormattedString>
      </Label.FormattedText>
    </Label>
    <Label Text="{Binding Caption}" FontSize="11" TextColor="{StaticResource Good}">
      <Label.Triggers>
        <DataTrigger TargetType="Label" Binding="{Binding Tone}" Value="bad">
          <Setter Property="TextColor" Value="{StaticResource Bad}"/>
        </DataTrigger>
      </Label.Triggers>
    </Label>
  </VerticalStackLayout>
</Border>
```

카드 5개 배치는 `Grid ColumnDefinitions="*,*,*,*,*" ColumnSpacing="8"`을 권장합니다. 현재 "이번 달 매출" 값이 카드 폭을 넘어 잘려 보이므로(`5,863,494,8`), 억 단위로 줄여 표기(예: `58.6억`)하거나 카드 폭을 넓혀야 합니다.

### 3-4. 사이드바 활성 메뉴

활성 항목 컨테이너에 다음을 적용합니다.

```xml
<Border Background="{StaticResource NavActiveBrush}"
        Stroke="#80F33283" StrokeThickness="1"
        StrokeShape="RoundRectangle 10" Padding="9,8">
```

비활성 항목의 텍스트는 `TextMuted`, 활성 항목은 흰색, 활성 아이콘은 `AccentHover`입니다.

---

## 4. 차트 (라이브러리 확인 필요)

MAUI 기본 차트가 없어 어떤 라이브러리를 쓰는지 확인이 필요합니다. 라이브러리와 무관하게 바꿔야 할 것은 아래 세 가지입니다.

1. **일 단위 집계**: 현재 매출 추이 차트는 거래 한 건 한 건을 점으로 찍어서 노이즈가 심합니다. 하루 합계로 집계한 14개 점만 넘깁니다.
2. **Y축 선형 스케일**: 현재 Y축이 로그 스케일(10만 / 100만 / 1000만)입니다. 일 집계 후에는 선형으로 바꿉니다.
3. **색상**: 선과 막대는 `#F33283`, 면적 채움은 핑크 50%에서 0%로 내려가는 세로 그라디언트, 격자선은 흰색 7%, 축 라벨은 흰색 55%입니다. 재고 현황 막대는 위 `#FF80B4`에서 아래 핑크 35%로 내려가는 세로 그라디언트에 상단 모서리를 둥글게(6) 합니다.

일 단위 집계 예시 (필드명은 가정):

```csharp
var daily = orders
    .Where(o => o.OrderedAt >= DateTime.Today.AddDays(-13))
    .GroupBy(o => DateOnly.FromDateTime(o.OrderedAt))
    .Select(g => new DailyRevenueDto(g.Key, g.Sum(o => o.TotalAmount)))
    .OrderBy(d => d.Date)
    .ToList();
```

---

## 5. 데이터 계약 (Web API, 선택)

기존 API 계약은 엔드포인트 4개로 제한되어 있고([[73-functional-spec-all-tabs]] 3-2절), 홈 판매현황용 조회는 여기에 없습니다. 추가하지 않는다면 홈만 Mock 서비스로 두는 방법이 있습니다.

```csharp
public record KpiDto(decimal Value, string Unit, decimal? DeltaPct, string? Note);
public record DailyRevenueDto(DateOnly Date, decimal Revenue);
public record CategoryStockDto(string Category, int Quantity);
public record HomeSummaryDto(
    KpiDto Revenue, KpiDto InventoryTurnover, KpiDto ReturnRate,
    KpiDto AvgOrderValue, KpiDto RepurchaseRate,
    IReadOnlyList<DailyRevenueDto> Revenue14d,
    IReadOnlyList<CategoryStockDto> StockByCategory);

[HttpGet("api/home/summary")]
public async Task<HomeSummaryDto> GetSummary() => await _home.BuildSummaryAsync();
```

MAUI 쪽에는 `IHomeDataService`를 두고, 지금은 Mock 구현이 위 DTO를 그대로 반환하게 합니다. 이후 `HttpClient`로 `GET /api/home/summary`를 호출하는 구현으로 교체하면 XAML 바인딩은 바꾸지 않아도 됩니다.

---

## 6. ASP.NET MVC 웹 스캐폴딩에 같은 스타일을 적용하는 경우 (참고)

`wwwroot/css/site.css`가 `:root` 변수 기반이라 변수만 덮어쓰면 됩니다. `wwwroot/css/dark-theme.css`를 새로 만들어 `_Layout.cshtml`에서 `site.css` 뒤에 링크하면 기존 파일은 그대로 둡니다.

```css
:root {
  --color-bg: #0A0A0E;
  --color-surface: rgba(255,255,255,.04);
  --color-border: rgba(255,255,255,.09);
  --color-border-strong: rgba(255,255,255,.18);
  --color-text: #FFFFFF;
  --color-text-muted: rgba(255,255,255,.6);
  --color-text-faint: rgba(255,255,255,.5);
  --color-red: #FF6B6B;
  --color-green: #4ADE80;
  --color-amber: #EF9F27;
}
body {
  background:
    radial-gradient(900px 500px at 100% 0%, rgba(243,50,131,.30), transparent 62%),
    radial-gradient(800px 500px at 0% 100%, rgba(124,58,237,.24), transparent 62%),
    #0A0A0E;
  background-attachment: fixed;
}
.stat-card, .widget-card {
  background: linear-gradient(160deg, rgba(255,255,255,.08), rgba(255,255,255,.015));
}
.nav-item.active, .nav-item:hover {
  background: linear-gradient(90deg, rgba(243,50,131,.38), rgba(243,50,131,.07));
  border: 1px solid rgba(243,50,131,.5);
}
.stat-card-unit { color: #FF80B4; }
.bar-track { background: rgba(255,255,255,.1); }
```

웹 홈(`Views/Home/Index.cshtml`)의 KPI는 발주추천 기준(대기중 / 오늘 승인 / 반려율 / 전체)이라 MAUI 홈의 판매 KPI와 내용이 다릅니다. 웹도 맞출지는 별도 결정이 필요합니다.

---

## 7. 확인이 필요한 것

| 항목 | 내용 | 확인 대상 |
| --- | --- | --- |
| 차트 라이브러리 | MAUI에서 사용 중인 차트 패키지 (4절 적용 방법이 달라짐) | 최민 |
| 홈 판매현황 조회 | `GET /api/home/summary` 추가 여부, 아니면 홈만 Mock 유지 | 최민 |
| 매출 데이터 출처 | 주문 데이터가 SQL Server(nqnqdb)에 적재되어 있어 API가 Dataverse가 아닌 SQL Server를 조회해야 할 수 있음 | 최민 · 임현제 |
| 반품율 20.5% | 임계치(TOP 15% / PANTS 20% / COLOR 10%)를 웃도는 수준이라 실제 집계 값인지 확인 | 최민 |
| 이번 달 매출 표기 | 원 단위 전체 표기 vs 억 단위 축약 | 팀 결정 |
