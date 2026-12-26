#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

#include "MurimHeroCameraModel.h"
#include "MurimHeroTypes.h"
#include "Policies/CondensedJsonPrintPolicy.h"
#include "Serialization/JsonWriter.h"
#include "UObject/ObjectKey.h"

class AMurimGameMode;
class AMurimHeroCharacter;
class AMurimPlayerController;
class FJsonObject;
class UPrimitiveComponent;
struct FMurimPlaytestStep;

/**
 * Drives the hero through the player's own controls and logs every frame (v0.3.0, tests/playtest/hero).
 * The playtest subsystem ticks after the world, so a row is the frame about to be drawn and a key pressed here acts on
 * the next frame. Time is counted in whole frames, so a fixed step gives the same key times at 30, 60 and 120 fps.
 */
class FMurimHeroPlaytest
{
public:
	/** Runs a hero_* step. False when the step is not one of them. OutFault names a broken script or build. */
	bool Execute(const FMurimPlaytestStep& Step, AMurimGameMode* GameMode, AMurimPlayerController* Controller,
	             const FString& OutDir, FString& OutFault);
	/** Logs the frame that has just been simulated. Call once per frame, before Advance. */
	void Observe(double DeltaSeconds, AMurimGameMode* GameMode, AMurimPlayerController* Controller);
	/** Feeds the running hold, route or await. False once it is over and the script may go on. */
	bool Advance();
	bool IsDriving() const
	{
		return Action != EAction::None;
	}
	/** Writes a log that the script left open, marked as incomplete, and gives the view back its own settings. */
	void Close();
	/** What went wrong while the scene was set up, once. Empty when nothing did. */
	FString TakeSetupFault();
	/** Shaders, pipelines, textures and meshes that are still being built. A picture taken before zero is not evidence.
	 */
	static int32 CountCompiling();
	/** The hero's place, framing and gait beside a picture. */
	void AppendMetadata(FJsonObject& Root, const AMurimGameMode* GameMode) const;

	void SetIdentity(const FString& InCheckId, const FString& InRunId)
	{
		CheckId = InCheckId;
		RunId = InRunId;
	}

private:
	enum class EAction : uint8
	{
		None,
		Hold,
		Await,
		Route
	};

	struct FEvent
	{
		double TimeSec = 0.0;
		FString Name;
		double Value = 0.0;
	};

	bool ExecuteDrive(const FMurimPlaytestStep& Step);
	bool ExecutePress(const FMurimPlaytestStep& Step);
	bool ExecuteLog(const FMurimPlaytestStep& Step, const FString& OutDir, FString& OutFault);
	void Place(const FMurimPlaytestStep& Step);
	void CheckPlacement();
	bool SetCameraOption(const FMurimPlaytestStep& Step);
	void SetTestDistance(double DistanceCm);

	void SetKeys(int32 Forward, int32 Right, bool bSprint);
	void SetGait(const FString& Gait);
	void Look(double YawDeg, double PitchDeg);
	void PressDoor();
	void Finish(const TCHAR* Reason);

	bool AdvanceRoute();
	bool IsAwaitedStateReached() const;
	FVector FollowPath(const FVector& Feet);
	void SteerByLook(double WantedYawDeg);
	void SteerByKeys(double WantedYawDeg);
	void PressDoorWhenNear(const FVector& Feet);

	void AddEvent(const TCHAR* Name, double Value = 0.0);
	int32 NameOf(const UPrimitiveComponent* Component);
	void AddMotionCells(const FVector& Feet);
	void AddFeetCells();
	void AddDrawnDirectionCells();
	void AddCameraCells(const FVector& Feet);
	void AddWorldCells(const FVector& Feet);
	int32 FindBlocker(double& OutHeightCm);
	void Add(double Value)
	{
		Cells.Add(Value);
	}
	using FLogWriter = TJsonWriter<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>;
	void WriteEvents(FLogWriter& Writer) const;
	void WriteRows(FLogWriter& Writer) const;
	bool WriteLog(bool bCompleted);

	TWeakObjectPtr<AMurimGameMode> Mode;
	TWeakObjectPtr<AMurimPlayerController> PC;
	TWeakObjectPtr<AMurimHeroCharacter> Hero;
	FString CheckId;
	FString RunId;

	EAction Action = EAction::None;
	int32 FramesLeft = 0;
	double FrameSec = 1.0 / 60.0;
	double LookYawRate = 0.0;
	double LookPitchRate = 0.0;
	double LookCountsX = 0.0; // Injected since the last logged frame
	double LookCountsY = 0.0;
	int32 KeyForward = 0;
	int32 KeyRight = 0;
	bool bKeySprint = false;
	double SetSpeedCmPerSec = 0.0;
	FString AwaitedState;

	TArray<FVector> Path;
	int32 PathIndex = 0;
	bool bSteerByKeys = false;
	bool bDoorPressed = false;
	double DoorWithinCm = 0.0;
	double BestRemainingCm = 0.0;
	int32 FramesWithoutProgress = 0;

	FVector PlacedFeet = FVector::ZeroVector;
	int32 PlacementFramesLeft = 0;
	FString SetupFault;          // Of the last placement. Every log until the next one carries it
	FString NewSetupFault;       // Not yet reported to the script
	double TestDistanceCm = 0.0; // Above zero while the camera stands further off than play allows

	bool bLogging = false;
	bool bLogFull = false;
	FString LogPath;
	double LogTimeSec = 0.0;
	FVector LastFeet = FVector::ZeroVector;
	TArray<double> Cells;
	int32 RowCount = 0;
	int32 MaxRows = 0;
	TArray<FEvent> Events;
	TArray<FString> Names;
	TMap<TObjectKey<UObject>, int32> NameIndex;
	FMurimHeroCameraConfig CameraConfig;
	FMurimHeroCameraOptions CameraOptions;
};

#endif
