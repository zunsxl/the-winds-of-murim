#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimUIStyleHelper.h"
#include "MurimPassTimeModalWidget.generated.h"

class UBorder;
class UImage;
class USizeBox;
class UTextBlock;
class UVerticalBox;
class UMurimTimeWeatherSubsystem;

/**
 * Forward-only Pass Time modal (ART-029, ART-014, CE-9, CE-10, AC-015, AC-016):
 * exposes current date/time + PassTimeDial, +1..+24 hour selector,
 * all 6 forward presets (Next Dawn, Next Day, Next Dusk, Next Night, +1 Day, Next Season),
 * Confirm (0.50 s ink fade), and Cancel.
 */
UCLASS()
class MURIMGAME_API UMurimPassTimeModalWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimPassTimeModalWidget(const FObjectInitializer& ObjectInitializer);

	void RefreshFromTimeWeather();
	void SelectPreset(EMurimPassTimePreset Preset);
	void SelectCustomHours(int32 Hours);
	void IncrementCustomHours(int32 Delta);

	UFUNCTION()
	void ClickConfirm();

	UFUNCTION()
	void ClickCancel();

	UFUNCTION()
	void HandleDecreaseHours();

	UFUNCTION()
	void HandleIncreaseHours();

	UFUNCTION()
	void HandleSelectCustomHours();

	UFUNCTION()
	void HandleNextDawn();

	UFUNCTION()
	void HandleNextDay();

	UFUNCTION()
	void HandleNextDusk();

	UFUNCTION()
	void HandleNextNight();

	UFUNCTION()
	void HandlePlusOneDay();

	UFUNCTION()
	void HandleNextSeason();

	EMurimPassTimePreset GetSelectedPreset() const { return SelectedPreset; }
	int32 GetSelectedCustomHours() const { return SelectedCustomHours; }
	FString GetCurrentReadoutText() const;
	FString GetPreviewReadoutText() const;
	const FMurimInkButtonRefs& GetPresetButtonRefs(EMurimPassTimePreset Preset) const;
	const FMurimInkButtonRefs& GetConfirmButtonRefs() const { return ConfirmBtn; }
	const FMurimInkButtonRefs& GetCancelButtonRefs() const { return CancelBtn; }
	UBorder* GetModalFrameBorder() const { return ModalFrameBorder; }

#if !UE_BUILD_SHIPPING
	void SetPlaytestControlPreviewState(EMurimControlType ControlType, EMurimControlState State);
#endif

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

private:
	void BuildHeaderAndStatusSection(UVerticalBox* Stack, UMurimUIStyleHelper* Helper, const FMurimUIThemeConfig& Theme);
	void BuildCustomHoursSection(UVerticalBox* Stack, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BuildPresetsAndFooterSection(UVerticalBox* Stack, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void BindButtonHandlers();
	void RefreshSelectionStyles();
	void UpdatePreviewText();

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
	TObjectPtr<UImage> PassTimeDialImage = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> CurrentTimeText = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> PreviewTargetText = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> CustomHoursValueText = nullptr;

	UPROPERTY()
	FMurimInkButtonRefs HoursMinusBtn;

	UPROPERTY()
	FMurimInkButtonRefs HoursPlusBtn;

	UPROPERTY()
	FMurimInkButtonRefs UseCustomHoursBtn;

	UPROPERTY()
	FMurimInkButtonRefs NextDawnBtn;

	UPROPERTY()
	FMurimInkButtonRefs NextDayBtn;

	UPROPERTY()
	FMurimInkButtonRefs NextDuskBtn;

	UPROPERTY()
	FMurimInkButtonRefs NextNightBtn;

	UPROPERTY()
	FMurimInkButtonRefs PlusOneDayBtn;

	UPROPERTY()
	FMurimInkButtonRefs NextSeasonBtn;

	UPROPERTY()
	FMurimInkButtonRefs ConfirmBtn;

	UPROPERTY()
	FMurimInkButtonRefs CancelBtn;

	EMurimPassTimePreset SelectedPreset = EMurimPassTimePreset::NextDawn;
	int32 SelectedCustomHours = 2;
};
