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

	void SetConfigIniOverride(const FString& InIniPath) { ConfigIniOverride = InIniPath; }
	void RefreshFromSettings();

	void SelectTab(EMurimSettingsTab Tab);
	EMurimSettingsTab GetActiveTab() const { return ActiveTab; }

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

	void SetScreenEdgePanning(bool bEnabled);
	void SetZoomToCursor(bool bEnabled);
	void SetAutoPitchOnZoom(bool bEnabled);
	void SetInvertOrbitYaw(bool bEnabled);
	void SetInvertPitchTilt(bool bEnabled);
	void SetCameraSensitivity(float NewSensitivity);
	void SetCameraSmoothing(float NewSmoothing);

	EMurimControlState GetApplyControlState() const;
	EMurimControlState GetResolutionControlState() const;
	EMurimControlState GetTabControlState(EMurimSettingsTab Tab) const;
	bool IsApplyButtonEnabled() const;
	bool IsResolutionDropdownEnabled() const;
	bool IsRenderScaleSliderEnabled() const;
	int32 GetControlsReferenceRowCount() const { return ControlsRowCount; }
	FString GetSensitivityReadoutText() const;
	FString GetSmoothingReadoutText() const;
	FString GetRenderScaleReadoutText() const;
	FString GetSharpnessReadoutText() const;
	FString GetEdgePanStatusText() const;
	FString GetVSyncStatusText() const;
	USizeBox* GetDividerSizeBox() const { return DividerSizer; }
	const FMurimInkButtonRefs& GetBackButtonRefs() const { return BackBtn; }
	const FMurimInkButtonRefs& GetTabDisplayButtonRefs() const { return TabDisplayBtn; }
	const FMurimInkButtonRefs& GetTabGraphicsButtonRefs() const { return TabGraphicsBtn; }

#if !UE_BUILD_SHIPPING
	void SetPlaytestControlPreviewState(EMurimControlType ControlType, EMurimControlState State);
#endif

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

private:
	void BuildTabsRow(UVerticalBox* RootStack, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildModalFooter(UVerticalBox* RootStack, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildDisplayTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildGraphicsTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildCameraTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildControlsTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 SmallPt);
	void BindTabAndFooterDelegates();
	void BindDisplayAndGraphicsDelegates();
	void BindCameraDelegates();
	void ApplyCameraSliderSetting(
		float FMurimCameraUserSettings::*FieldPtr,
		float NewValue,
		const FVector2D& Range,
		USlider* Slider,
		UTextBlock* ValueText);
	void ConfigureComboBoxStyle(
		UComboBoxString* Combo,
		UMurimUIStyleHelper* Helper,
		const FComboBoxStyle& ComboStyle,
		const FTableRowStyle& RowStyle);
	void PopulateResolutionOptions();
	void PopulateUpscalerOptions();
	void UpdateDisplayControlStates();
	void UpdateGraphicsControlStates();
	FMurimDisplayGraphicsSettings BuildPendingDisplayGraphics() const;
	void SyncCameraToggleUi(UCheckBox* Box, UTextBlock* Label, bool bEnabled);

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
	void HandleEdgePanChanged(bool bIsChecked);

	UFUNCTION()
	void HandleZoomToCursorChanged(bool bIsChecked);

	UFUNCTION()
	void HandleAutoPitchChanged(bool bIsChecked);

	UFUNCTION()
	void HandleInvertOrbitChanged(bool bIsChecked);

	UFUNCTION()
	void HandleInvertTiltChanged(bool bIsChecked);

	UFUNCTION()
	void HandleSensitivityChanged(float NewValue);

	UFUNCTION()
	void HandleSmoothingChanged(float NewValue);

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
	TObjectPtr<UCheckBox> EdgePanCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> EdgePanStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<UCheckBox> ZoomToCursorCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> ZoomToCursorStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<UCheckBox> AutoPitchCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> AutoPitchStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<UCheckBox> InvertOrbitCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> InvertOrbitStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<UCheckBox> InvertTiltCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> InvertTiltStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<USlider> SensitivitySlider = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> SensitivityValueText = nullptr;

	UPROPERTY()
	TObjectPtr<USlider> SmoothingSlider = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> SmoothingValueText = nullptr;

	UPROPERTY()
	TObjectPtr<UScrollBox> CameraScrollBox = nullptr;

	UPROPERTY()
	TObjectPtr<UScrollBox> ControlsScrollBox = nullptr;

	UPROPERTY()
	FMurimInkButtonRefs BackBtn;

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
