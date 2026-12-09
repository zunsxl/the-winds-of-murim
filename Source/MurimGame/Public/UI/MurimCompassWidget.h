#pragma once

#include "CoreMinimal.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimUITypes.h"
#include "MurimCompassWidget.generated.h"

class AMurimCameraRig;
class UBorder;
class UButton;
class UImage;
class UTextBlock;

/**
 * Rotating Dark Lacquer-Ink Compass rose (ART-013) tracking -CameraYawDeg and
 * triggering smooth North alignment on click (CE-10, AC-006, T-ENG-08).
 */
UCLASS()
class MURIMGAME_API UMurimCompassWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimCompassWidget(const FObjectInitializer& ObjectInitializer);

	void SetCameraRig(AMurimCameraRig* InRig);
	void UpdateFromCameraYaw(float CameraYawDeg);
	void SyncFromCameraRig();

	UFUNCTION()
	void ClickCompass();

	float GetNeedleAngleDeg() const
	{
		return CurrentNeedleAngleDeg;
	}
	EMurimControlState GetControlState() const
	{
		return CurrentState;
	}
	UButton* GetCompassButton() const
	{
		return CompassButton;
	}

#if !UE_BUILD_SHIPPING
	void SetPlaytestPreviewState(EMurimControlState State);
#endif

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	UFUNCTION()
	void HandleHovered();

	UFUNCTION()
	void HandleUnhovered();

	UFUNCTION()
	void HandlePressed();

	UFUNCTION()
	void HandleReleased();

	void ApplyCompassState(EMurimControlState NewState);

	UPROPERTY()
	TObjectPtr<UBorder> CompassBorder = nullptr;

	UPROPERTY()
	TObjectPtr<UButton> CompassButton = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> CompassBaseImage = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> CompassNeedleImage = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> NorthLabelText = nullptr;

	TWeakObjectPtr<AMurimCameraRig> CachedCameraRig;
	float CurrentNeedleAngleDeg = 0.0f;
	bool bNeedleSynced = false;
	EMurimControlState CurrentState = EMurimControlState::Idle;
};
