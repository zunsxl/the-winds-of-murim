#include "UI/MurimClockPanel.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/ScaleBox.h"
#include "Components/TextBlock.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Math/UnrealMathUtility.h"
#include "UI/MurimUIHelpers.h"
#include "World/MurimWorldSubsystem.h"

namespace
{
const TCHAR* SeasonDisplayName(Murim::ESeason Season)
{
    static const TCHAR* const Names[] = {TEXT("Spring"), TEXT("Summer"), TEXT("Autumn"), TEXT("Winter")};
    const int32 Idx = static_cast<int32>(Season);
    return (Idx >= 0 && Idx < Murim::NumSeasons) ? Names[Idx] : TEXT("Spring");
}

const TCHAR* SpeedDisplayName(Murim::EClockSpeed Speed)
{
    static const TCHAR* const Names[] = {TEXT("Ordinary"), TEXT("Fast"), TEXT("Fastest")};
    const int32 Idx = static_cast<int32>(Speed);
    return (Idx >= 0 && Idx < 3) ? Names[Idx] : TEXT("Ordinary");
}

const TCHAR* WeatherDisplayName(Murim::EWeather Weather)
{
    static const TCHAR* const Names[] = {TEXT("Clear"), TEXT("Overcast"), TEXT("Rain"), TEXT("Mist"), TEXT("Snow")};
    const int32 Idx = static_cast<int32>(Weather);
    return (Idx >= 0 && Idx < Murim::NumWeatherTypes) ? Names[Idx] : TEXT("Clear");
}
} // namespace

void UMurimClockPanel::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    EnsureResourcesLoaded();
    EnsureWidgetTreeBuilt();
}

TSharedRef<SWidget> UMurimClockPanel::RebuildWidget()
{
    EnsureResourcesLoaded();
    EnsureWidgetTreeBuilt();
    return Super::RebuildWidget();
}

void UMurimClockPanel::NativeConstruct()
{
    Super::NativeConstruct();
    SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    ConfigureExistingButtons();
    BindButtonClicks();
    MurimUI::RegisterPointerBlocker(this, this);

    if (UMurimWorldSubsystem* Subsystem = GetWorld() ? GetWorld()->GetSubsystem<UMurimWorldSubsystem>() : nullptr)
    {
        BindToWorldSubsystem(Subsystem);
    }
}

void UMurimClockPanel::NativeDestruct()
{
    bPointerOverPanel = false;
    MurimUI::UnregisterPointerBlocker(this, this);
    UnbindAllDelegates();
    Super::NativeDestruct();
}

void UMurimClockPanel::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
    Super::NativeTick(MyGeometry, InDeltaTime);

    if (const UMurimWorldSubsystem* Subsystem = BoundWorldSubsystem.Get())
    {
        UpdateDialMarker(Subsystem->GetDate().TickOfDay);
    }
}

bool UMurimClockPanel::NativeSupportsKeyboardFocus() const
{
    return false;
}

FReply UMurimClockPanel::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    (void)InGeometry;
    (void)InMouseEvent;
    return FReply::Handled();
}

FReply UMurimClockPanel::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    (void)InGeometry;
    return MurimUI::HandlePanelMouseButtonDown(InMouseEvent);
}

void UMurimClockPanel::NativeOnMouseEnter(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    Super::NativeOnMouseEnter(InGeometry, InMouseEvent);
    bPointerOverPanel = true;
}

void UMurimClockPanel::NativeOnMouseLeave(const FPointerEvent& InMouseEvent)
{
    Super::NativeOnMouseLeave(InMouseEvent);
    bPointerOverPanel = false;
}

bool UMurimClockPanel::IsPointerOverPanel() const
{
    return bPointerOverPanel || IsHovered() || (SlipBackground && SlipBackground->IsHovered());
}

#if !UE_BUILD_SHIPPING
bool UMurimClockPanel::ContainsViewportPosition(const FVector2D& ViewportPos, const FIntPoint& ViewportSize) const
{
    const MurimUI::FPanelFallbackLayout1080 Layout{SlipWidth, SlipHeight, 0.0f};
    return MurimUI::IsViewportPosInsidePanel(this, SlipPanel, ViewportPos, ViewportSize, Layout);
}

FMurimClockPanelSnapshot UMurimClockPanel::GetClockPanelSnapshot() const
{
    FMurimClockPanelSnapshot Snap;
    Snap.bVisible = IsInViewport() && IsVisible();
    Snap.DateString = GetDateString();
    Snap.StateString = GetStateString();
    Snap.WeatherString = GetWeatherString();
    Snap.HintString = GetHintString();
    Snap.DialMarkerCenter = GetDialMarkerPosition();
    Snap.bSunMarkerVisible = IsSunMarkerVisible();
    Snap.bMoonMarkerVisible = IsMoonMarkerVisible();
    Snap.bPauseSelected = IsButtonSelected(EMurimClockButton::Pause);
    Snap.bOrdinarySelected = IsButtonSelected(EMurimClockButton::Ordinary);
    Snap.bFastSelected = IsButtonSelected(EMurimClockButton::Fast);
    Snap.bFastestSelected = IsButtonSelected(EMurimClockButton::Fastest);
    Snap.bSupportsKeyboardFocus = NativeSupportsKeyboardFocus();

    const EMurimClockButton AllBtns[] = {EMurimClockButton::Pause, EMurimClockButton::Ordinary, EMurimClockButton::Fast,
                                         EMurimClockButton::Fastest};
    for (EMurimClockButton Kind : AllBtns)
    {
        if (const UButton* Btn = GetClockButton(Kind))
        {
            if (Btn->GetIsFocusable())
            {
                Snap.bAnyButtonFocusable = true;
            }
        }
    }

    const FIntPoint ViewportSize = MurimUI::ResolveViewportSizeOrDefault(this);
    const MurimUI::FPanelFallbackLayout1080 Layout{SlipWidth, SlipHeight, 0.0f};
    Snap.SlipBounds = MurimUI::ComputeWidgetViewportBounds(this, SlipPanel, ViewportSize, Layout);

    if (SlipPanel && SlipPanel->GetCachedGeometry().GetLocalSize().X > 1.0f)
    {
        const FSlateRect SlipRect = SlipPanel->GetCachedGeometry().GetLayoutBoundingRect();
        for (const UTextBlock* Block : GetAllTextBlocks())
        {
            if (Block && Block->GetCachedGeometry().GetLocalSize().X > 1.0f)
            {
                const FSlateRect TextRect = Block->GetCachedGeometry().GetLayoutBoundingRect();
                if (TextRect.Left < SlipRect.Left - 1.5f || TextRect.Top < SlipRect.Top - 1.5f ||
                    TextRect.Right > SlipRect.Right + 1.5f || TextRect.Bottom > SlipRect.Bottom + 1.5f)
                {
                    Snap.bAnyTextOutOfSlipBounds = true;
                    break;
                }
            }
        }
    }

    return Snap;
}
#endif

void UMurimClockPanel::BindToWorldSubsystem(UMurimWorldSubsystem* InSubsystem)
{
    if (UMurimWorldSubsystem* Prev = BoundWorldSubsystem.Get())
    {
        if (DateChangedHandle.IsValid())
        {
            Prev->OnDateChanged.Remove(DateChangedHandle);
        }
        if (WeatherChangedHandle.IsValid())
        {
            Prev->OnWeatherChanged.Remove(WeatherChangedHandle);
        }
        if (ClockStateChangedHandle.IsValid())
        {
            Prev->OnClockStateChanged.Remove(ClockStateChangedHandle);
        }
    }
    DateChangedHandle.Reset();
    WeatherChangedHandle.Reset();
    ClockStateChangedHandle.Reset();
    BoundWorldSubsystem = InSubsystem;

    if (InSubsystem)
    {
        DateChangedHandle = InSubsystem->OnDateChanged.AddUObject(this, &UMurimClockPanel::HandleDateChanged);
        WeatherChangedHandle = InSubsystem->OnWeatherChanged.AddUObject(this, &UMurimClockPanel::HandleWeatherChanged);
        ClockStateChangedHandle =
            InSubsystem->OnClockStateChanged.AddUObject(this, &UMurimClockPanel::HandleClockStateChanged);
        SyncAllFromSubsystem();
    }
}

FString UMurimClockPanel::FormatDateString(const Murim::FCalendarDate& Date)
{
    return FString::Printf(TEXT("Year %lld %s %s %s Day %d"), Date.Year, MurimUI::SeparatorGlyph,
                           SeasonDisplayName(Date.Season), MurimUI::SeparatorGlyph, Date.Day);
}

FString UMurimClockPanel::FormatClockStateString(bool bRunning, Murim::EClockSpeed Speed)
{
    if (bRunning)
    {
        return FString(SpeedDisplayName(Speed));
    }
    return FString::Printf(TEXT("Paused %s %s"), MurimUI::SeparatorGlyph, SpeedDisplayName(Speed));
}

FString UMurimClockPanel::FormatWeatherString(Murim::EWeather Weather)
{
    return FString(WeatherDisplayName(Weather));
}

FString UMurimClockPanel::FormatHintString()
{
    return FString::Printf(TEXT("F1 %s Controls"), MurimUI::SeparatorGlyph);
}

void UMurimClockPanel::ComputeDialMarkerState(int32 TickOfDay, bool& OutIsSun, FVector2D& OutCenter)
{
    const int32 ClampedTick = FMath::Clamp(TickOfDay, 0, Murim::TicksPerDay - 1);
    OutIsSun = (ClampedTick < Murim::DuskEndTick);

    double AngleDeg = 0.0;
    if (OutIsSun)
    {
        AngleDeg = 180.0 * static_cast<double>(ClampedTick) / static_cast<double>(Murim::DuskEndTick);
    }
    else
    {
        const double NightTicks = static_cast<double>(Murim::TicksPerDay - Murim::DuskEndTick);
        AngleDeg = 180.0 * static_cast<double>(ClampedTick - Murim::DuskEndTick) / NightTicks;
    }

    const double AngleRad = FMath::DegreesToRadians(AngleDeg);
    OutCenter.X = static_cast<double>(DialCenterX) - static_cast<double>(DialRadius) * FMath::Cos(AngleRad);
    OutCenter.Y = static_cast<double>(DialCenterY) - static_cast<double>(DialRadius) * FMath::Sin(AngleRad);
}

FString UMurimClockPanel::GetDateString() const
{
    return DateText ? DateText->GetText().ToString() : FString();
}

FString UMurimClockPanel::GetStateString() const
{
    return ClockStateText ? ClockStateText->GetText().ToString() : FString();
}

FString UMurimClockPanel::GetWeatherString() const
{
    return WeatherText ? WeatherText->GetText().ToString() : FString();
}

FString UMurimClockPanel::GetHintString() const
{
    return HintText ? HintText->GetText().ToString() : FString();
}

FVector2D UMurimClockPanel::GetDialMarkerPosition() const
{
    return LastDialMarkerCenter;
}

bool UMurimClockPanel::IsSunMarkerVisible() const
{
    return bShowingSunMarker && (!SunMarkerImage || SunMarkerImage->GetVisibility() != ESlateVisibility::Collapsed);
}

bool UMurimClockPanel::IsMoonMarkerVisible() const
{
    return !bShowingSunMarker && (!MoonMarkerImage || MoonMarkerImage->GetVisibility() != ESlateVisibility::Collapsed);
}

bool UMurimClockPanel::IsButtonSelected(EMurimClockButton Button) const
{
    const int32 Idx = static_cast<int32>(Button);
    return (Idx >= 0 && Idx < 4) ? bButtonSelectedFlags[Idx] : false;
}

UButton* UMurimClockPanel::GetClockButton(EMurimClockButton Button) const
{
    switch (Button)
    {
        case EMurimClockButton::Pause:
            return PauseButton;
        case EMurimClockButton::Ordinary:
            return OrdinaryButton;
        case EMurimClockButton::Fast:
            return FastButton;
        case EMurimClockButton::Fastest:
            return FastestButton;
        default:
            return nullptr;
    }
}

UTextBlock* UMurimClockPanel::GetClockButtonLabel(EMurimClockButton Button) const
{
    switch (Button)
    {
        case EMurimClockButton::Pause:
            return PauseButtonText;
        case EMurimClockButton::Ordinary:
            return OrdinaryButtonText;
        case EMurimClockButton::Fast:
            return FastButtonText;
        case EMurimClockButton::Fastest:
            return FastestButtonText;
        default:
            return nullptr;
    }
}

UWidget* UMurimClockPanel::GetSlipContainer() const
{
    return SlipPanel;
}

TArray<UTextBlock*> UMurimClockPanel::GetAllTextBlocks() const
{
    TArray<UTextBlock*> Out;
    if (DateText)
    {
        Out.Add(DateText);
    }
    if (WeatherText)
    {
        Out.Add(WeatherText);
    }
    if (ClockStateText)
    {
        Out.Add(ClockStateText);
    }
    if (PauseButtonText)
    {
        Out.Add(PauseButtonText);
    }
    if (OrdinaryButtonText)
    {
        Out.Add(OrdinaryButtonText);
    }
    if (FastButtonText)
    {
        Out.Add(FastButtonText);
    }
    if (FastestButtonText)
    {
        Out.Add(FastestButtonText);
    }
    if (HintText)
    {
        Out.Add(HintText);
    }
    return Out;
}

void UMurimClockPanel::HandlePauseClicked()
{
    if (IsClockInputBlockedByHold())
    {
        return;
    }
    if (UMurimWorldSubsystem* Subsystem = BoundWorldSubsystem.Get())
    {
        Subsystem->TogglePause();
    }
}

void UMurimClockPanel::HandleOrdinaryClicked()
{
    HandleSpeedButtonClicked(Murim::EClockSpeed::Ordinary);
}

void UMurimClockPanel::HandleFastClicked()
{
    HandleSpeedButtonClicked(Murim::EClockSpeed::Fast);
}

void UMurimClockPanel::HandleFastestClicked()
{
    HandleSpeedButtonClicked(Murim::EClockSpeed::Fastest);
}

void UMurimClockPanel::EnsureResourcesLoaded()
{
    if (bResourcesLoaded)
    {
        return;
    }
    bResourcesLoaded = true;

    const FLinearColor Paper = MurimUI::GetPaperToneColor();
    const FLinearColor Ink = MurimUI::GetInkColor();
    const FLinearColor HoverTint = FLinearColor(0.88f, 0.83f, 0.73f, 1.0f);
    const FLinearColor PressedTint = FLinearColor(0.78f, 0.73f, 0.63f, 1.0f);
    const FLinearColor SelectedTint = FLinearColor(0.82f, 0.74f, 0.58f, 1.0f);

    UTexture2D* TexNormal = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_Button_Normal"));
    UTexture2D* TexHover = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_Button_Hover"));
    UTexture2D* TexPressed = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_Button_Pressed"));
    UTexture2D* TexSelected = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_Button_Selected"));

    ButtonNormalBrush = MurimUI::MakeNineSliceBrush(TexNormal, 12.0f / 64.0f, Paper);
    ButtonHoverBrush = MurimUI::MakeNineSliceBrush(TexHover, 12.0f / 64.0f, HoverTint);
    ButtonPressedBrush = MurimUI::MakeNineSliceBrush(TexPressed, 12.0f / 64.0f, PressedTint);
    ButtonSelectedBrush = MurimUI::MakeNineSliceBrush(TexSelected, 12.0f / 64.0f, SelectedTint);

    UnselectedButtonStyle = MurimUI::MakeZeroSoundButtonStyle(ButtonNormalBrush, ButtonHoverBrush, ButtonPressedBrush);
    SelectedButtonStyle =
        MurimUI::MakeZeroSoundButtonStyle(ButtonSelectedBrush, ButtonSelectedBrush, ButtonPressedBrush);

    static const TCHAR* const WeatherPaths[Murim::NumWeatherTypes] = {
        TEXT("/Game/UI/Art/T_UI_Weather_Clear"), TEXT("/Game/UI/Art/T_UI_Weather_Overcast"),
        TEXT("/Game/UI/Art/T_UI_Weather_Rain"), TEXT("/Game/UI/Art/T_UI_Weather_Mist"),
        TEXT("/Game/UI/Art/T_UI_Weather_Snow")};
    WeatherBrushes.SetNum(Murim::NumWeatherTypes);
    for (int32 Idx = 0; Idx < Murim::NumWeatherTypes; ++Idx)
    {
        WeatherBrushes[Idx] =
            MurimUI::MakeImageBrush(MurimUI::LoadOptionalTexture(WeatherPaths[Idx]), FVector2D(32.0f, 32.0f), Ink);
    }
}

void UMurimClockPanel::EnsureWidgetTreeBuilt()
{
    if (!WidgetTree || WidgetTree->RootWidget)
    {
        return;
    }

    const FLinearColor Paper = MurimUI::GetPaperToneColor();
    const FLinearColor Ink = MurimUI::GetInkColor();

    RootCanvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("RootCanvas"));
    RootCanvas->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    WidgetTree->RootWidget = RootCanvas;

    SlipPanel = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("SlipPanel"));
    SlipPanel->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    MurimUI::AddAnchoredWidgetToCanvas(RootCanvas, SlipPanel,
                                       {FAnchors(0.5f, 0.0f, 0.5f, 0.0f), FVector2D(0.5f, 0.0f), FVector2D(0.0f, 0.0f),
                                        FVector2D(SlipWidth, SlipHeight)});

    SlipBackground = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SlipBackground"));
    SlipBackground->SetVisibility(ESlateVisibility::Visible);
    UTexture2D* FrameTex = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_ClockFrame"));
    SlipBackground->SetBrush(MurimUI::MakeNineSliceBrush(FrameTex, 24.0f / 96.0f, Paper));
    MurimUI::AddWidgetToCanvas(SlipPanel, SlipBackground, FVector2D(0.0f, 0.0f), FVector2D(SlipWidth, SlipHeight));

    BuildDialWidgets(Ink);
    BuildInfoTextWidgets(Ink);
    BuildControlButtons(Ink);
}

void UMurimClockPanel::BuildDialWidgets(const FLinearColor& InkColor)
{
    DialCanvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("DialCanvas"));
    DialCanvas->SetVisibility(ESlateVisibility::HitTestInvisible);
    MurimUI::AddWidgetToCanvas(SlipPanel, DialCanvas, FVector2D(16.0f, 18.0f), FVector2D(DialSize, DialSize));

    DialFaceImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("DialFaceImage"));
    DialFaceImage->SetVisibility(ESlateVisibility::HitTestInvisible);
    UTexture2D* FaceTex = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_DialFace"));
    DialFaceImage->SetBrush(
        MurimUI::MakeImageBrush(FaceTex, FVector2D(DialSize, DialSize), FLinearColor(0.85f, 0.80f, 0.70f, 1.0f)));
    MurimUI::AddWidgetToCanvas(DialCanvas, DialFaceImage, FVector2D(0.0f, 0.0f), FVector2D(DialSize, DialSize));

    SunMarkerImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("SunMarkerImage"));
    SunMarkerImage->SetVisibility(ESlateVisibility::HitTestInvisible);
    UTexture2D* SunTex = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_DialSun"));
    SunMarkerImage->SetBrush(MurimUI::MakeImageBrush(SunTex, FVector2D(DialMarkerSize, DialMarkerSize),
                                                     FLinearColor(0.85f, 0.55f, 0.15f, 1.0f)));
    MurimUI::AddWidgetToCanvas(DialCanvas, SunMarkerImage, FVector2D(34.0f, 48.0f),
                               FVector2D(DialMarkerSize, DialMarkerSize));

    MoonMarkerImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("MoonMarkerImage"));
    MoonMarkerImage->SetVisibility(ESlateVisibility::Collapsed);
    UTexture2D* MoonTex = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_DialMoon"));
    MoonMarkerImage->SetBrush(MurimUI::MakeImageBrush(MoonTex, FVector2D(DialMarkerSize, DialMarkerSize), InkColor));
    MurimUI::AddWidgetToCanvas(DialCanvas, MoonMarkerImage, FVector2D(34.0f, 48.0f),
                               FVector2D(DialMarkerSize, DialMarkerSize));
}

void UMurimClockPanel::BuildInfoTextWidgets(const FLinearColor& InkColor)
{
    DateScaleBox = WidgetTree->ConstructWidget<UScaleBox>(UScaleBox::StaticClass(), TEXT("DateScaleBox"));
    DateScaleBox->SetVisibility(ESlateVisibility::HitTestInvisible);
    DateScaleBox->SetStretch(EStretch::ScaleToFitX);
    DateScaleBox->SetStretchDirection(EStretchDirection::DownOnly);
    MurimUI::AddWidgetToCanvas(SlipPanel, DateScaleBox, FVector2D(120.0f, 16.0f), FVector2D(376.0f, 36.0f));

    DateText = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), TEXT("DateText"));
    MurimUI::ApplyTextAppearance(DateText, 26, true, InkColor);
    DateText->SetText(FText::FromString(FormatDateString(Murim::FCalendarDate())));
    DateScaleBox->AddChild(DateText);

    WeatherIcon = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("WeatherIcon"));
    WeatherIcon->SetVisibility(ESlateVisibility::HitTestInvisible);
    if (WeatherBrushes.IsValidIndex(0))
    {
        WeatherIcon->SetBrush(WeatherBrushes[0]);
    }
    MurimUI::AddWidgetToCanvas(SlipPanel, WeatherIcon, FVector2D(120.0f, 66.0f), FVector2D(32.0f, 32.0f));

    WeatherText = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), TEXT("WeatherText"));
    WeatherText->SetVisibility(ESlateVisibility::HitTestInvisible);
    MurimUI::ApplyTextAppearance(WeatherText, 22, false, InkColor);
    WeatherText->SetText(FText::FromString(FormatWeatherString(Murim::EWeather::Clear)));
    MurimUI::AddWidgetToCanvas(SlipPanel, WeatherText, FVector2D(160.0f, 68.0f), FVector2D(132.0f, 30.0f));

    ClockStateText = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), TEXT("ClockStateText"));
    ClockStateText->SetVisibility(ESlateVisibility::HitTestInvisible);
    MurimUI::ApplyTextAppearance(ClockStateText, 20, true, InkColor);
    ClockStateText->SetText(FText::FromString(FormatClockStateString(false, Murim::EClockSpeed::Ordinary)));
    MurimUI::AddWidgetToCanvas(SlipPanel, ClockStateText, FVector2D(300.0f, 68.0f), FVector2D(204.0f, 30.0f));

    HintText = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), TEXT("HintText"));
    HintText->SetVisibility(ESlateVisibility::HitTestInvisible);
    MurimUI::ApplyTextAppearance(HintText, 18, false, InkColor);
    HintText->SetJustification(ETextJustify::Right);
    HintText->SetText(FText::FromString(FormatHintString()));
    MurimUI::AddWidgetToCanvas(SlipPanel, HintText, FVector2D(512.0f, 84.0f), FVector2D(392.0f, 26.0f));
}

void UMurimClockPanel::BuildControlButtons(const FLinearColor& InkColor)
{
    (void)InkColor;
    CreateControlButton(512.0f, TEXT("Pause"), PauseButton, PauseButtonText);
    CreateControlButton(612.0f, TEXT("Ordinary"), OrdinaryButton, OrdinaryButtonText);
    CreateControlButton(712.0f, TEXT("Fast"), FastButton, FastButtonText);
    CreateControlButton(812.0f, TEXT("Fastest"), FastestButton, FastestButtonText);
}

void UMurimClockPanel::CreateControlButton(float PosX, const TCHAR* LabelText, TObjectPtr<UButton>& OutButton,
                                           TObjectPtr<UTextBlock>& OutLabel)
{
    const FString BtnName = FString::Printf(TEXT("%sButton"), LabelText);
    const FString TxtName = FString::Printf(TEXT("%sButtonText"), LabelText);

    OutButton = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), *BtnName);
    MurimUI::ConfigureNonFocusableButton(OutButton, UnselectedButtonStyle);
    MurimUI::AddWidgetToCanvas(SlipPanel, OutButton, FVector2D(PosX, 16.0f), FVector2D(92.0f, 36.0f));

    OutLabel = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), *TxtName);
    OutLabel->SetVisibility(ESlateVisibility::HitTestInvisible);
    MurimUI::ApplyTextAppearance(OutLabel, 18, false, MurimUI::GetInkColor());
    OutLabel->SetJustification(ETextJustify::Center);
    OutLabel->SetText(FText::FromString(LabelText));
    OutButton->AddChild(OutLabel);
}

void UMurimClockPanel::ConfigureExistingButtons()
{
    if (SlipBackground)
    {
        SlipBackground->SetVisibility(ESlateVisibility::Visible);
    }
    MurimUI::ConfigureNonFocusableButton(PauseButton, UnselectedButtonStyle);
    MurimUI::ConfigureNonFocusableButton(OrdinaryButton, UnselectedButtonStyle);
    MurimUI::ConfigureNonFocusableButton(FastButton, UnselectedButtonStyle);
    MurimUI::ConfigureNonFocusableButton(FastestButton, UnselectedButtonStyle);
    if (HintText)
    {
        HintText->SetText(FText::FromString(FormatHintString()));
    }
}

void UMurimClockPanel::BindButtonClicks()
{
    if (bButtonsBound)
    {
        return;
    }
    bButtonsBound = true;
    if (PauseButton)
    {
        PauseButton->OnClicked.AddDynamic(this, &UMurimClockPanel::HandlePauseClicked);
    }
    if (OrdinaryButton)
    {
        OrdinaryButton->OnClicked.AddDynamic(this, &UMurimClockPanel::HandleOrdinaryClicked);
    }
    if (FastButton)
    {
        FastButton->OnClicked.AddDynamic(this, &UMurimClockPanel::HandleFastClicked);
    }
    if (FastestButton)
    {
        FastestButton->OnClicked.AddDynamic(this, &UMurimClockPanel::HandleFastestClicked);
    }
}

void UMurimClockPanel::UnbindAllDelegates()
{
    BindToWorldSubsystem(nullptr);

    if (bButtonsBound)
    {
        if (PauseButton)
        {
            PauseButton->OnClicked.RemoveDynamic(this, &UMurimClockPanel::HandlePauseClicked);
        }
        if (OrdinaryButton)
        {
            OrdinaryButton->OnClicked.RemoveDynamic(this, &UMurimClockPanel::HandleOrdinaryClicked);
        }
        if (FastButton)
        {
            FastButton->OnClicked.RemoveDynamic(this, &UMurimClockPanel::HandleFastClicked);
        }
        if (FastestButton)
        {
            FastestButton->OnClicked.RemoveDynamic(this, &UMurimClockPanel::HandleFastestClicked);
        }
        bButtonsBound = false;
    }
}

void UMurimClockPanel::HandleDateChanged()
{
    if (const UMurimWorldSubsystem* Subsystem = BoundWorldSubsystem.Get())
    {
        if (DateText)
        {
            DateText->SetText(FText::FromString(FormatDateString(Subsystem->GetDate())));
        }
    }
}

void UMurimClockPanel::HandleWeatherChanged()
{
    if (const UMurimWorldSubsystem* Subsystem = BoundWorldSubsystem.Get())
    {
        const Murim::EWeather Current = Subsystem->GetWeather().Current;
        if (WeatherText)
        {
            WeatherText->SetText(FText::FromString(FormatWeatherString(Current)));
        }
        if (WeatherIcon)
        {
            const int32 Idx = FMath::Clamp(static_cast<int32>(Current), 0, Murim::NumWeatherTypes - 1);
            if (WeatherBrushes.IsValidIndex(Idx))
            {
                WeatherIcon->SetBrush(WeatherBrushes[Idx]);
            }
        }
    }
}

void UMurimClockPanel::HandleClockStateChanged()
{
    if (const UMurimWorldSubsystem* Subsystem = BoundWorldSubsystem.Get())
    {
        const bool bRunning = Subsystem->IsRunning();
        const Murim::EClockSpeed Speed = Subsystem->GetSpeed();
        if (ClockStateText)
        {
            ClockStateText->SetText(FText::FromString(FormatClockStateString(bRunning, Speed)));
        }

        ApplyButtonSelectionLook(EMurimClockButton::Pause, !bRunning);
        ApplyButtonSelectionLook(EMurimClockButton::Ordinary, bRunning && Speed == Murim::EClockSpeed::Ordinary);
        ApplyButtonSelectionLook(EMurimClockButton::Fast, bRunning && Speed == Murim::EClockSpeed::Fast);
        ApplyButtonSelectionLook(EMurimClockButton::Fastest, bRunning && Speed == Murim::EClockSpeed::Fastest);
    }
}

void UMurimClockPanel::SyncAllFromSubsystem()
{
    HandleDateChanged();
    HandleWeatherChanged();
    HandleClockStateChanged();
    if (const UMurimWorldSubsystem* Subsystem = BoundWorldSubsystem.Get())
    {
        UpdateDialMarker(Subsystem->GetDate().TickOfDay);
    }
}

void UMurimClockPanel::UpdateDialMarker(int32 TickOfDay)
{
    bool bIsSun = true;
    FVector2D Center = FVector2D::ZeroVector;
    ComputeDialMarkerState(TickOfDay, bIsSun, Center);
    bShowingSunMarker = bIsSun;
    LastDialMarkerCenter = Center;

    const FVector2D TopLeft(Center.X - DialMarkerSize * 0.5, Center.Y - DialMarkerSize * 0.5);
    if (SunMarkerImage)
    {
        SunMarkerImage->SetVisibility(bIsSun ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
        if (UCanvasPanelSlot* SunSlot = Cast<UCanvasPanelSlot>(SunMarkerImage->Slot))
        {
            SunSlot->SetPosition(TopLeft);
        }
    }
    if (MoonMarkerImage)
    {
        MoonMarkerImage->SetVisibility(!bIsSun ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
        if (UCanvasPanelSlot* MoonSlot = Cast<UCanvasPanelSlot>(MoonMarkerImage->Slot))
        {
            MoonSlot->SetPosition(TopLeft);
        }
    }
}

void UMurimClockPanel::ApplyButtonSelectionLook(EMurimClockButton Kind, bool bSelected)
{
    const int32 Idx = static_cast<int32>(Kind);
    if (Idx >= 0 && Idx < 4)
    {
        bButtonSelectedFlags[Idx] = bSelected;
    }

    if (UButton* Button = GetClockButton(Kind))
    {
        Button->SetStyle(bSelected ? SelectedButtonStyle : UnselectedButtonStyle);
    }
    if (UTextBlock* Label = GetClockButtonLabel(Kind))
    {
        MurimUI::ApplyTextAppearance(Label, 18, bSelected, MurimUI::GetInkColor());
    }
}

bool UMurimClockPanel::IsClockInputBlockedByHold() const
{
    const UMurimWorldSubsystem* Subsystem = BoundWorldSubsystem.Get();
    if (!Subsystem)
    {
        return true;
    }
    return EnumHasAnyFlags(Subsystem->GetHolds(), Murim::EHold::Loading | Murim::EHold::Menu | Murim::EHold::Unfocused);
}

void UMurimClockPanel::HandleSpeedButtonClicked(Murim::EClockSpeed Speed)
{
    if (IsClockInputBlockedByHold())
    {
        return;
    }
    if (UMurimWorldSubsystem* Subsystem = BoundWorldSubsystem.Get())
    {
        Subsystem->SelectSpeed(Speed);
    }
}
