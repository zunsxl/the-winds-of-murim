#pragma once

#include "CoreMinimal.h"
#include "MurimCoreTypes.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimUITypes.h"
#include "MurimCompassWidget.generated.h"

class AMurimGameMode;
class AMurimGhostCamera;
class UBorder;
class UCanvasPanel;
class UHorizontalBox;
class UImage;
class UMurimTimeWeatherSubsystem;
class UOverlay;
class UTextBlock;

/**
 * Top-center horizontal Compass Ribbon & Shuangjin District Indicator (ART-013, EC-8, AC-021):
 * continuously scrolls HeadingFromNorthDeg = WrapAngle360(CameraYawDeg + 90.0) with
 * cinnabar N emphasis and displays the active district subtitle beneath the ribbon.
 */
UCLASS()
class MURIMGAME_API UMurimCompassWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimCompassWidget(const FObjectInitializer& ObjectInitializer);

	void SetGhostCamera(AMurimGhostCamera* InGhostCamera);
	void UpdateFromCameraAndDistrict(float CameraYawDeg, const FString& InDistrictName);
	void SyncFromWorld();

	float GetHeadingFromNorthDeg() const { return HeadingFromNorthDeg; }
	float GetStripTranslationPx() const { return CurrentStripTranslationPx; }
	FString GetDistrictDisplayName() const;

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void BuildRibbonInterior(class USizeBox* RibbonSizer, class UMurimUIStyleHelper* Helper,
	                         const struct FMurimUIThemeConfig& Theme);
	AMurimGameMode* ResolveGameModeCached();
	UMurimTimeWeatherSubsystem* ResolveTimeWeatherCached();
	UPROPERTY()
	TObjectPtr<UBorder> RibbonBorder = nullptr;

	UPROPERTY()
	TObjectPtr<UOverlay> TickClipOverlay = nullptr;

	UPROPERTY()
	TObjectPtr<UCanvasPanel> CompassTrackCanvas = nullptr;

	UPROPERTY()
	TObjectPtr<UOverlay> CompassTrackOverlay = nullptr;

	UPROPERTY()
	TObjectPtr<UHorizontalBox> RibbonTicksStrip = nullptr;

	UPROPERTY()
	TArray<TObjectPtr<UImage>> RibbonTickTiles;

	UPROPERTY()
	TObjectPtr<UHorizontalBox> CardinalLabelsStrip = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> CenterMarkImage = nullptr;

	UPROPERTY()
	TObjectPtr<UBorder> DistrictSubtitleBorder = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> DistrictLabelText = nullptr;

	TWeakObjectPtr<AMurimGameMode> CachedGameMode;
	TWeakObjectPtr<UMurimTimeWeatherSubsystem> CachedTimeWeather;
	TWeakObjectPtr<AMurimGhostCamera> CachedGhostCamera;
	float HeadingFromNorthDeg = 0.0f;
	float CurrentStripTranslationPx = 0.0f;
	bool bSyncedOnce = false;
	bool bDistrictLabelSynced = false;
	EMurimDistrictId LastPolledDistrictId = EMurimDistrictId::Count;
	FString CachedDistrictName = TEXT("Twin-Ford Wharves & Timber Docks");
};
