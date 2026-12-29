#pragma once

#include "CoreMinimal.h"
#include "MurimCoreTypes.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimLotusGuard.h"
#include "UI/MurimUIStyleHelper.h"
#include "MurimHudBarWidget.generated.h"

class UBorder;
class UImage;
class USizeBox;
class UTextBlock;
class UMurimTimeWeatherSubsystem;

/**
 * Lotus Guard in hero view. In inspection mode the exploration badge (ART-012, DEC-100, AC-002)
 * presents Year/Season/Day, Sun/Moon dial + phase label, and Weather icon + label.
 * Contains zero speed/pause/menu buttons.
 */
UCLASS()
class MURIMGAME_API UMurimHudBarWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimHudBarWidget(const FObjectInitializer& ObjectInitializer);

	void BindToTimeWeather(UMurimTimeWeatherSubsystem* InTimeWeather);
	void RefreshFromTimeWeather();
	void SyncPlayerHud(float DeltaSeconds = 0.0f);
	const FMurimLotusGuard* GetLotusGuard() const { return Guard.GetPtrOrNull(); }

	FString GetCalendarText() const;
	FString GetYearText() const;
	FString GetSeasonText() const;
	FString GetDayText() const;
	FString GetDayPhaseText() const;
	FString GetWeatherText() const;
	float GetSunMoonDialAngleDeg() const { return CurrentDialAngleDeg; }
	FString GetSeasonIconPath() const { return CurrentSeasonIconPath; }
	FString GetWeatherIconPath() const { return CurrentWeatherIconPath; }
	FMargin GetHudBarPadding() const;
	FVector2D GetDialSizePx() const;
	bool HasDuplicateSeasonLabelWidget() const;
	bool HasAnyInteractiveButtons() const;

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual int32 NativePaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect,
	                          FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style,
	                          bool bParentEnabled) const override;

private:
	TOptional<FMurimLotusGuard> Guard;
	void UnbindTimeWeather();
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

	TWeakObjectPtr<UMurimTimeWeatherSubsystem> CachedTimeWeather;
	FDelegateHandle TimeWeatherHandle;

	int32 CachedYear = 1;
	EMurimSeason CachedSeason = EMurimSeason::Spring;
	int32 CachedDay = 1;
	EMurimWeatherState CachedWeather = EMurimWeatherState::Clear;
	EMurimDayPhase CachedDayPhase = EMurimDayPhase::Day;
	float CurrentDialAngleDeg = 0.0f;
	bool bHudDisplaySynced = false;
	FString CurrentSeasonIconPath;
	FString CurrentWeatherIconPath;
};
