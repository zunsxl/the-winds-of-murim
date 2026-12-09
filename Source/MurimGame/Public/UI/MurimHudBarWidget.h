#pragma once

#include "CoreMinimal.h"
#include "MurimCoreTypes.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimUIStyleHelper.h"
#include "MurimHudBarWidget.generated.h"

class UBorder;
class UImage;
class USizeBox;
class UTextBlock;
class UMurimTimeWeatherSubsystem;

/**
 * Minimal Dark Lacquer-Ink HUD bar (ART-012) presenting Year/Season/Day, Sun/Moon dial,
 * Weather icon+label, Pause/Normal/Fast/Fastest controls, and integrated Menu button.
 */
UCLASS()
class MURIMGAME_API UMurimHudBarWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimHudBarWidget(const FObjectInitializer& ObjectInitializer);

	void BindToTimeWeather(UMurimTimeWeatherSubsystem* InTimeWeather);
	void RefreshFromTimeWeather();

	UFUNCTION()
	void ClickPauseButton();

	UFUNCTION()
	void ClickNormalButton();

	UFUNCTION()
	void ClickFastButton();

	UFUNCTION()
	void ClickFastestButton();

	UFUNCTION()
	void ClickMenuButton();

	void ClickSpeedButton(EMurimClockSpeed Speed);

	FString GetCalendarText() const;
	FString GetYearText() const;
	FString GetSeasonText() const;
	FString GetDayText() const;
	FString GetDayPhaseText() const;
	FString GetWeatherText() const;
	float GetSunMoonDialAngleDeg() const
	{
		return CurrentDialAngleDeg;
	}
	FString GetSeasonIconPath() const
	{
		return CurrentSeasonIconPath;
	}
	FString GetWeatherIconPath() const
	{
		return CurrentWeatherIconPath;
	}
	EMurimControlState GetClockButtonState(EMurimClockSpeed Speed) const;
	FString GetClockButtonMarker(EMurimClockSpeed Speed) const;
	FMargin GetHudBarPadding() const;
	FVector2D GetDialSizePx() const;
	bool HasDuplicateSeasonLabelWidget() const;
	const FMurimInkButtonRefs& GetNormalButtonRefs() const
	{
		return NormalBtn;
	}

#if !UE_BUILD_SHIPPING
	void SetPlaytestClockPreviewState(EMurimControlState State);
#endif

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

private:
	void UnbindTimeWeather();
	void BuildClockButtonsSection(class UHorizontalBox* BarRow, UMurimUIStyleHelper* Helper, int32 BodyPt);
	void UpdateClockButtonStates(bool bPaused, EMurimClockSpeed ActiveSpeed);
	void ApplySeasonDisplay(EMurimSeason Season, UMurimUIStyleHelper* Helper);
	void ApplyWeatherDisplay(EMurimWeatherState Weather, UMurimUIStyleHelper* Helper);
	void ApplyDayPhaseDisplay(EMurimDayPhase Phase, float TimeOfDay01);

	UPROPERTY()
	TObjectPtr<UBorder> HudBarBorder = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> CalendarText = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> SeasonIconImage = nullptr;

	UPROPERTY()
	TObjectPtr<USizeBox> DialSizer = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> SunMoonDialBgImage = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> SunMoonDialNeedleImage = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> DayPhaseLabelText = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> WeatherIconImage = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> WeatherLabelText = nullptr;

	UPROPERTY()
	FMurimInkButtonRefs PauseBtn;

	UPROPERTY()
	FMurimInkButtonRefs NormalBtn;

	UPROPERTY()
	FMurimInkButtonRefs FastBtn;

	UPROPERTY()
	FMurimInkButtonRefs FastestBtn;

	UPROPERTY()
	FMurimInkButtonRefs MenuBtn;

	TWeakObjectPtr<UMurimTimeWeatherSubsystem> CachedTimeWeather;
	FDelegateHandle TimeWeatherChangedHandle;

	EMurimControlState ClockStates[4] = {EMurimControlState::Idle, EMurimControlState::Selected,
	                                     EMurimControlState::Idle, EMurimControlState::Idle};
	float CurrentDialAngleDeg = 0.0f;
	int32 CachedYear = 1;
	int32 CachedDay = 1;
	EMurimSeason CachedSeason = EMurimSeason::Spring;
	EMurimWeatherState CachedWeather = EMurimWeatherState::Clear;
	EMurimDayPhase CachedDayPhase = EMurimDayPhase::Day;
	bool bCachedPaused = false;
	EMurimClockSpeed CachedActiveSpeed = EMurimClockSpeed::Normal;
	bool bDisplayCacheValid = false;
	FString CurrentSeasonLabel = TEXT("Spring");
	FString CurrentSeasonIconPath;
	FString CurrentWeatherIconPath;
};
