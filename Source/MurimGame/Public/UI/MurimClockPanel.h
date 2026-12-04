#pragma once

#include "Blueprint/UserWidget.h"
#include "CoreMinimal.h"
#include "Player/MurimPointerBlocker.h"
#include "Sim/MurimSimTypes.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"
#include "MurimClockPanel.generated.h"

class UBorder;
class UButton;
class UCanvasPanel;
class UImage;
class UScaleBox;
class UTextBlock;
class UMurimWorldSubsystem;

/** Identifies the four interactive controls on the clock panel (§3.7). */
enum class EMurimClockButton : uint8
{
    Pause = 0,
    Ordinary = 1,
    Fast = 2,
    Fastest = 3
};

#if !UE_BUILD_SHIPPING
/** Read-only snapshot of UMurimClockPanel text, dial, selection, and bounds for automated playtests (§3.4.3). */
struct MURIMGAME_API FMurimClockPanelSnapshot
{
    bool bVisible = false;
    FString DateString;
    FString StateString;
    FString WeatherString;
    FString HintString;
    FVector2D DialMarkerCenter = FVector2D::ZeroVector;
    bool bSunMarkerVisible = false;
    bool bMoonMarkerVisible = false;
    bool bPauseSelected = false;
    bool bOrdinarySelected = false;
    bool bFastSelected = false;
    bool bFastestSelected = false;
    bool bSupportsKeyboardFocus = false;
    bool bAnyButtonFocusable = false;
    bool bAnyTextOutOfSlipBounds = false;
    FBox2D SlipBounds = FBox2D(ForceInit);
};
#endif

/**
 * Top-centre paper-slip clock panel (§3.7, ART-012).
 * Text and button styles update strictly on subsystem change delegates;
 * only the dial marker position updates per frame in zero-allocation NativeTick.
 */
UCLASS()
class MURIMGAME_API UMurimClockPanel : public UUserWidget, public IMurimPointerBlocker
{
    GENERATED_BODY()

public:
    static constexpr float SlipWidth = 920.0f;
    static constexpr float SlipHeight = 124.0f;
    static constexpr float DialSize = 88.0f;
    static constexpr float DialCenterX = 44.0f;
    static constexpr float DialCenterY = 58.0f;
    static constexpr float DialRadius = 30.0f;
    static constexpr float DialMarkerSize = 20.0f;

    virtual void NativeOnInitialized() override;
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
    virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
    virtual bool NativeSupportsKeyboardFocus() const override;

    virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual void NativeOnMouseEnter(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual void NativeOnMouseLeave(const FPointerEvent& InMouseEvent) override;

    virtual bool IsPointerOverPanel() const override;

#if !UE_BUILD_SHIPPING
    virtual bool ContainsViewportPosition(const FVector2D& ViewportPos, const FIntPoint& ViewportSize) const override;
    FMurimClockPanelSnapshot GetClockPanelSnapshot() const;
#endif

    /** Binds to the given world subsystem (or unbinds if null) and performs initial text/style/dial sync. */
    void BindToWorldSubsystem(UMurimWorldSubsystem* InSubsystem);

    /** Pure formatters matching §3.7 exactly. */
    static FString FormatDateString(const Murim::FCalendarDate& Date);
    static FString FormatClockStateString(bool bRunning, Murim::EClockSpeed Speed);
    static FString FormatWeatherString(Murim::EWeather Weather);
    static FString FormatHintString();
    static void ComputeDialMarkerState(int32 TickOfDay, bool& OutIsSun, FVector2D& OutCenter);

    /** Test & inspection accessors (T-ENG-10, T-ENG-11, T-ENG-13). */
    FString GetDateString() const;
    FString GetStateString() const;
    FString GetWeatherString() const;
    FString GetHintString() const;
    FVector2D GetDialMarkerPosition() const;
    bool IsSunMarkerVisible() const;
    bool IsMoonMarkerVisible() const;
    bool IsButtonSelected(EMurimClockButton Button) const;
    UButton* GetClockButton(EMurimClockButton Button) const;
    UTextBlock* GetClockButtonLabel(EMurimClockButton Button) const;
    UWidget* GetSlipContainer() const;
    TArray<UTextBlock*> GetAllTextBlocks() const;

    /** Programmatic button activation matching UButton::OnClicked (§3.7, §3.9.3). */
    UFUNCTION()
    void HandlePauseClicked();

    UFUNCTION()
    void HandleOrdinaryClicked();

    UFUNCTION()
    void HandleFastClicked();

    UFUNCTION()
    void HandleFastestClicked();

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UCanvasPanel> RootCanvas;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UCanvasPanel> SlipPanel;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UBorder> SlipBackground;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UCanvasPanel> DialCanvas;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UImage> DialFaceImage;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UImage> SunMarkerImage;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UImage> MoonMarkerImage;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UScaleBox> DateScaleBox;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> DateText;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UImage> WeatherIcon;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> WeatherText;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> ClockStateText;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UButton> PauseButton;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> PauseButtonText;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UButton> OrdinaryButton;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> OrdinaryButtonText;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UButton> FastButton;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> FastButtonText;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UButton> FastestButton;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> FastestButtonText;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> HintText;

private:
    void EnsureResourcesLoaded();
    void EnsureWidgetTreeBuilt();
    void BuildDialWidgets(const FLinearColor& InkColor);
    void BuildInfoTextWidgets(const FLinearColor& InkColor);
    void BuildControlButtons(const FLinearColor& InkColor);
    void CreateControlButton(float PosX, const TCHAR* LabelText, TObjectPtr<UButton>& OutButton,
                             TObjectPtr<UTextBlock>& OutLabel);
    void ConfigureExistingButtons();

    void BindButtonClicks();
    void UnbindAllDelegates();
    void HandleDateChanged();
    void HandleWeatherChanged();
    void HandleClockStateChanged();
    void SyncAllFromSubsystem();
    void UpdateDialMarker(int32 TickOfDay);
    void ApplyButtonSelectionLook(EMurimClockButton Kind, bool bSelected);
    bool IsClockInputBlockedByHold() const;
    void HandleSpeedButtonClicked(Murim::EClockSpeed Speed);

    TWeakObjectPtr<UMurimWorldSubsystem> BoundWorldSubsystem;
    FDelegateHandle DateChangedHandle;
    FDelegateHandle WeatherChangedHandle;
    FDelegateHandle ClockStateChangedHandle;

    UPROPERTY(Transient)
    FSlateBrush ButtonNormalBrush;

    UPROPERTY(Transient)
    FSlateBrush ButtonHoverBrush;

    UPROPERTY(Transient)
    FSlateBrush ButtonPressedBrush;

    UPROPERTY(Transient)
    FSlateBrush ButtonSelectedBrush;

    UPROPERTY(Transient)
    FButtonStyle UnselectedButtonStyle;

    UPROPERTY(Transient)
    FButtonStyle SelectedButtonStyle;

    UPROPERTY(Transient)
    TArray<FSlateBrush> WeatherBrushes;

    FVector2D LastDialMarkerCenter = FVector2D(DialCenterX, DialCenterY);
    bool bResourcesLoaded = false;
    bool bButtonsBound = false;
    bool bPointerOverPanel = false;
    bool bShowingSunMarker = true;
    bool bButtonSelectedFlags[4] = {false, true, false, false};
};
