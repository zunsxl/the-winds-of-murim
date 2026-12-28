#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimUIStyleHelper.h"
#include "MurimSettingsModalWidget.generated.h"

class UBorder;
class UCheckBox;
class UComboBoxString;
class UImage;
class UScrollBox;
class USizeBox;
class USlider;
class UTextBlock;
class UVerticalBox;
class UWidgetSwitcher;
struct FMurimHeroUserSettings;

/**
 * Shared Settings & Controls modal (F-06, ART-013, ART-014, EC-13, AC-018, T-ENG-11).
 * Supports Display (with Apply & Resolution disabled rules), immediate Camera controls,
 * and a read-only Controls Reference table.
 */
UCLASS()
class MURIMGAME_API UMurimSettingsModalWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimSettingsModalWidget(const FObjectInitializer& ObjectInitializer);

	void SetConfigIniOverride(const FString& InIniPath)
	{
		ConfigIniOverride = InIniPath;
	}
	virtual void ReleaseSlateResources(bool bReleaseChildren) override;
	void RefreshFromSettings();

	void SelectTab(EMurimSettingsTab Tab);
	EMurimSettingsTab GetActiveTab() const
	{
		return ActiveTab;
	}

	void SetPendingWindowMode(EMurimWindowModeOption Mode);
	void SetPendingResolution(int32 Width, int32 Height);
	void SetPendingVSync(bool bEnabled);
	void SetPendingGraphicsPreset(EMurimGraphicsQualityPreset Preset);
	void SetPendingUpscalerMode(EMurimUpscalerMode Mode);
	void SetPendingRenderScalePct(float Pct);
	void SetPendingUpscalerSharpness(float Sharpness);

	UFUNCTION()
	void ClickApplyDisplay();

	UFUNCTION()
	void ClickBack();

	void SetMouseLookSensitivity(float NewSensitivity);
	void SetInvertLookY(bool bEnabled);
	void SetBaseFlightSpeedCmPerSec(float NewSpeed);

	/** Hero camera and controls (v0.3.0). Saved and applied at once, like the rest of this tab. */
	void SetHeroFovDeg(float NewFovDeg);
	void SetHeroDistanceScale(float NewScale);
	void SetHeroRecenter(bool bEnabled);
	void SetHeroLeftShoulder(bool bEnabled);
	void SetHeroMotionBlur(bool bEnabled);
	void SetHeroSprintToggle(bool bEnabled);

	EMurimControlState GetApplyControlState() const;
	EMurimControlState GetResolutionControlState() const;
	EMurimControlState GetTabControlState(EMurimSettingsTab Tab) const;
	bool IsApplyButtonEnabled() const;
	bool IsResolutionDropdownEnabled() const;
	bool IsRenderScaleSliderEnabled() const;
	int32 GetControlsReferenceRowCount() const
	{
		return ControlsRowCount;
	}
	FString GetSensitivityReadoutText() const;
	FString GetBaseFlightSpeedReadoutText() const;
	FString GetInvertLookYStatusText() const;
	FString GetRenderScaleReadoutText() const;
	FString GetSharpnessReadoutText() const;
	FString GetVSyncStatusText() const;
	USizeBox* GetDividerSizeBox() const
	{
		return DividerSizer;
	}
	const FMurimInkButtonRefs& GetBackButtonRefs() const
	{
		return BackBtn;
	}
	const FMurimInkButtonRefs& GetApplyButtonRefs() const
	{
		return ApplyBtn;
	}
	const FMurimInkButtonRefs& GetTabDisplayButtonRefs() const
	{
		return TabDisplayBtn;
	}
	const FMurimInkButtonRefs& GetTabGraphicsButtonRefs() const
	{
		return TabGraphicsBtn;
	}
	const FMurimInkButtonRefs& GetTabCameraButtonRefs() const
	{
		return TabCameraBtn;
	}
	const FMurimInkButtonRefs& GetTabControlsButtonRefs() const
	{
		return TabControlsBtn;
	}
	UBorder* GetModalFrameBorder() const
	{
		return ModalFrameBorder;
	}
	UWidget* GetWindowModeWidget() const;
	UWidget* GetVSyncWidget() const;
	UWidget* GetVSyncStatusWidget() const;
	UWidget* GetInvertLookYWidget() const;
	UWidget* GetInvertLookYStatusWidget() const;
	UWidget* GetBaseFlightSpeedWidget() const;
	UWidget* GetBaseFlightSpeedValueWidget() const;
	/** Every control and readout of the hero rows, for measuring the area they cover. */
	TArray<const UWidget*> GetHeroSettingWidgets() const;
	FString GetHeroFovReadoutText() const;
	FString GetHeroDistanceReadoutText() const;

#if !UE_BUILD_SHIPPING
	void SetPlaytestControlPreviewState(EMurimControlType ControlType, EMurimControlState State);
#endif

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

private:
#if !UE_BUILD_SHIPPING
	void PreviewTabs(UMurimUIStyleHelper* Helper, EMurimControlState State);
	void PreviewCheckboxes(UMurimUIStyleHelper* Helper, EMurimControlState State);
	void PreviewDropdowns(UMurimUIStyleHelper* Helper, EMurimControlState State);
	void PreviewSliders(UMurimUIStyleHelper* Helper, EMurimControlState State);
#endif
	void BuildTabsRow(UVerticalBox* RootStack, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildModalFooter(UVerticalBox* RootStack, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildDisplayTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildGraphicsTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildCameraTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildHeroRows(UVerticalBox* Box, UMurimUIStyleHelper* Helper);
	void BuildControlsTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 SmallPt);
	void BindTabAndFooterDelegates();
	void BindDisplayAndGraphicsDelegates();
	void BindCameraDelegates();
	void BindHeroDelegates();
	void ApplyCameraSliderSetting(float FMurimCameraUserSettings::* FieldPtr, float NewValue, const FVector2D& Range,
	                              USlider* Slider, UTextBlock* ValueText);
	void ConfigureComboBoxStyle(UComboBoxString* Combo, UMurimUIStyleHelper* Helper, const FComboBoxStyle& ComboStyle,
	                            const FTableRowStyle& RowStyle);
	void PopulateResolutionOptions();
	void PopulateUpscalerOptions();
	void UpdateDisplayControlStates();
	void UpdateGraphicsControlStates();
	FMurimDisplayGraphicsSettings BuildPendingDisplayGraphics() const;
	void SyncCameraToggleUi(UCheckBox* Box, UTextBlock* Label, bool bEnabled);
	void RefreshDisplayAndGraphicsRows();
	void RefreshCameraRows(const FMurimCameraUserSettings& Cam);
	void RefreshHeroRows();
	void SaveHeroSetting(TFunctionRef<void(FMurimHeroUserSettings&)> Change);
	TArray<USlider*> GetSliders() const;
	TArray<UCheckBox*> GetCheckBoxes() const;

	UFUNCTION()
	void HandleTabDisplayClicked();

	UFUNCTION()
	void HandleTabGraphicsClicked();

	UFUNCTION()
	void HandleTabCameraClicked();

	UFUNCTION()
	void HandleTabControlsClicked();

	UFUNCTION()
	void HandleWindowModeChanged(FString SelectedItem, ESelectInfo::Type SelectionType);

	UFUNCTION()
	void HandleResolutionChanged(FString SelectedItem, ESelectInfo::Type SelectionType);

	UFUNCTION()
	void HandleVSyncChanged(bool bIsChecked);

	UFUNCTION()
	void HandleQualityPresetChanged(FString SelectedItem, ESelectInfo::Type SelectionType);

	UFUNCTION()
	void HandleUpscalerModeChanged(FString SelectedItem, ESelectInfo::Type SelectionType);

	UFUNCTION()
	void HandleRenderScaleChanged(float NewValue);

	UFUNCTION()
	void HandleUpscalerSharpnessChanged(float NewValue);

	UFUNCTION()
	void HandleInvertLookYChanged(bool bIsChecked);

	UFUNCTION()
	void HandleSensitivityChanged(float NewValue);

	UFUNCTION()
	void HandleBaseFlightSpeedChanged(float NewValue);

	UFUNCTION()
	void HandleHeroFovChanged(float NewValue);

	UFUNCTION()
	void HandleHeroDistanceChanged(float NewValue);

	UFUNCTION()
	void HandleHeroRecenterChanged(bool bIsChecked);

	UFUNCTION()
	void HandleHeroLeftShoulderChanged(bool bIsChecked);

	UFUNCTION()
	void HandleHeroMotionBlurChanged(bool bIsChecked);

	UFUNCTION()
	void HandleHeroSprintToggleChanged(bool bIsChecked);

	UFUNCTION()
	UWidget* HandleGenerateDropdownItem(FString Item);

	UPROPERTY()
	TObjectPtr<UBorder> DimBackdrop = nullptr;

	UPROPERTY()
	TObjectPtr<UBorder> ModalFrameBorder = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> HeaderText = nullptr;

	UPROPERTY()
	TObjectPtr<USizeBox> DividerSizer = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> DividerImage = nullptr;

	UPROPERTY()
	FMurimInkButtonRefs TabDisplayBtn;

	UPROPERTY()
	FMurimInkButtonRefs TabGraphicsBtn;

	UPROPERTY()
	FMurimInkButtonRefs TabCameraBtn;

	UPROPERTY()
	FMurimInkButtonRefs TabControlsBtn;

	UPROPERTY()
	TObjectPtr<UWidgetSwitcher> TabSwitcher = nullptr;

	UPROPERTY()
	TObjectPtr<UComboBoxString> WindowModeCombo = nullptr;

	UPROPERTY()
	TObjectPtr<UComboBoxString> ResolutionCombo = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> ResolutionStateLabel = nullptr;

	UPROPERTY()
	TObjectPtr<UCheckBox> VSyncCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> VSyncStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<UComboBoxString> QualityPresetCombo = nullptr;

	UPROPERTY()
	TObjectPtr<UComboBoxString> UpscalerModeCombo = nullptr;

	UPROPERTY()
	TObjectPtr<USlider> RenderScaleSlider = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> RenderScaleValueText = nullptr;

	UPROPERTY()
	TObjectPtr<USlider> UpscalerSharpnessSlider = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> UpscalerSharpnessValueText = nullptr;

	UPROPERTY()
	FMurimInkButtonRefs ApplyBtn;

	UPROPERTY()
	TObjectPtr<UCheckBox> InvertLookYCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> InvertLookYStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<USlider> SensitivitySlider = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> SensitivityValueText = nullptr;

	UPROPERTY()
	TObjectPtr<USlider> BaseFlightSpeedSlider = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> BaseFlightSpeedValueText = nullptr;

	UPROPERTY()
	TObjectPtr<USlider> HeroFovSlider = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> HeroFovValueText = nullptr;

	UPROPERTY()
	TObjectPtr<USlider> HeroDistanceSlider = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> HeroDistanceValueText = nullptr;

	UPROPERTY()
	TObjectPtr<UCheckBox> HeroRecenterCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> HeroRecenterStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<UCheckBox> HeroLeftShoulderCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> HeroLeftShoulderStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<UCheckBox> HeroMotionBlurCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> HeroMotionBlurStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<UCheckBox> HeroSprintToggleCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> HeroSprintToggleStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<UScrollBox> CameraScrollBox = nullptr;

	UPROPERTY()
	TObjectPtr<UScrollBox> ControlsScrollBox = nullptr;

	UPROPERTY()
	FMurimInkButtonRefs BackBtn;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> GeneratedDropdownItems;

	TArray<FIntPoint> SupportedResolutions;
	TArray<EMurimUpscalerMode> AvailableUpscalers;
	FString ConfigIniOverride;
	EMurimSettingsTab ActiveTab = EMurimSettingsTab::Display;
	EMurimWindowModeOption PendingWindowMode = EMurimWindowModeOption::BorderlessWindowed;
	int32 PendingWidth = 1920;
	int32 PendingHeight = 1080;
	bool bPendingVSync = true;
	EMurimGraphicsQualityPreset PendingQualityPreset = EMurimGraphicsQualityPreset::High;
	EMurimUpscalerMode PendingUpscalerMode = EMurimUpscalerMode::TSR;
	float PendingRenderScalePct = 100.0f;
	float PendingUpscalerSharpness = 0.35f;
	bool bSuppressUiCallbacks = false;
	int32 ControlsRowCount = 0;
};
