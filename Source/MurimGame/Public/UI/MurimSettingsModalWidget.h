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

	UFUNCTION()
	void ClickApplyDisplay();

	UFUNCTION()
	void ClickBack();

	void SetScreenEdgePanning(bool bEnabled);
	void SetCameraSensitivity(float NewSensitivity);

	EMurimControlState GetApplyControlState() const;
	EMurimControlState GetResolutionControlState() const;
	EMurimControlState GetTabControlState(EMurimSettingsTab Tab) const;
	bool IsApplyButtonEnabled() const;
	bool IsResolutionDropdownEnabled() const;
	int32 GetControlsReferenceRowCount() const { return ControlsRowCount; }
	FString GetSensitivityReadoutText() const;
	FString GetEdgePanStatusText() const;
	FString GetVSyncStatusText() const;
	USizeBox* GetDividerSizeBox() const { return DividerSizer; }
	const FMurimInkButtonRefs& GetBackButtonRefs() const { return BackBtn; }
	const FMurimInkButtonRefs& GetTabDisplayButtonRefs() const { return TabDisplayBtn; }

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
	void BuildDisplayTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildCameraTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildControlsTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 SmallPt);
	void PopulateResolutionOptions();
	void UpdateDisplayControlStates();

	UFUNCTION()
	void HandleTabDisplayClicked();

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
	void HandleEdgePanChanged(bool bIsChecked);

	UFUNCTION()
	void HandleSensitivityChanged(float NewValue);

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
	FMurimInkButtonRefs ApplyBtn;

	UPROPERTY()
	TObjectPtr<UCheckBox> EdgePanCheckbox = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> EdgePanStatusText = nullptr;

	UPROPERTY()
	TObjectPtr<USlider> SensitivitySlider = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> SensitivityValueText = nullptr;

	UPROPERTY()
	TObjectPtr<UScrollBox> ControlsScrollBox = nullptr;

	UPROPERTY()
	FMurimInkButtonRefs BackBtn;

	TArray<FIntPoint> SupportedResolutions;
	FString ConfigIniOverride;
	EMurimSettingsTab ActiveTab = EMurimSettingsTab::Display;
	EMurimWindowModeOption PendingWindowMode = EMurimWindowModeOption::BorderlessWindowed;
	int32 PendingWidth = 1920;
	int32 PendingHeight = 1080;
	bool bPendingVSync = true;
	bool bSuppressUiCallbacks = false;
	int32 ControlsRowCount = 0;
};
