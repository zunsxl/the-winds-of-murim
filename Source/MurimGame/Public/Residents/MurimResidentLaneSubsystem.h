#pragma once

#include "CoreMinimal.h"
#include "MurimResidentLaneModel.h"
#include "Subsystems/WorldSubsystem.h"
#include "MurimResidentLaneSubsystem.generated.h"

class AMurimResidentActor;
class FMurimClockModel;
class FMurimFootpaths;
class UInstancedStaticMeshComponent;
class UMurimResidentMoveSubsystem;
class UMurimResidentNavigationSubsystem;
class UMurimResidentSubsystem;
class UMurimTimeWeatherSubsystem;

/**
 * Drives only five workers on the east terrace. The standing cast owns the actors for the
 * world's lifetime. Orders run before the existing movement and navigation steps, including out of sight.
 */
UCLASS()
class MURIMGAME_API UMurimResidentLaneSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	void Reset();
	/** Only a new session and the covered pass-time cut may place someone directly at an appointment. */
	void OnTimeJump();
	void Step(double DeltaSeconds);
	const FMurimLaneOrder* CurrentOrder(int32 ResidentId) const;

#if !UE_BUILD_SHIPPING
	/** Existing editor fixtures summon a stationary cast. The live-lane tests explicitly opt in. */
	void EnableForTest()
	{
		bTestLane = true;
	}
	void StepForTest(const FMurimClockModel& Clock, uint64 Seed, double DeltaSeconds);
	bool IsAtAppointment(int32 ResidentId) const;
	bool HoldsPassageForTest(int32 ResidentId) const;
	const UInstancedStaticMeshComponent* LinenForTest() const;
#endif

private:
	enum class EStage : uint8
	{
		Leaving,
		Walking,
		Turning,
		Arranging,
		Settling,
		Doing
	};

	struct FStop
	{
		FVector Feet = FVector::ZeroVector;
		double Yaw = 0.0;
	};

	struct FResident
	{
		TWeakObjectPtr<AMurimResidentActor> Person;
		FMurimResidentRoutine Routine;
		FStop Stops[static_cast<int32>(EMurimLanePlace::Visit) + 1];
		int32 House = INDEX_NONE;
		FMurimLaneOrder Order;
		uint64 NextTick = 0;
		double SecondsLeft = 0.0;
		EStage Stage = EStage::Leaving;
		double Delay = 0.0;
		double SettleSec = 0.0;
		double BatchSec = 0.0;
		int32 Batch = 0;
		int32 Passage = 0;
		bool bPlaying = false;
		bool bWarned = false;

		const FStop& Goal() const
		{
			return Stops[static_cast<int32>(Order.Place)];
		}
	};

	struct FStreet
	{
		UMurimResidentSubsystem& Cast;
		UMurimResidentMoveSubsystem& Moves;
		UMurimResidentNavigationSubsystem& Travel;
		UMurimTimeWeatherSubsystem& Time;
	};

	void Run(const FMurimClockModel& Clock, uint64 Seed, double DeltaSeconds);
	void RunStreet(FStreet& Street, const FMurimClockModel& Clock, uint64 Seed, double DeltaSeconds);
	void Open(FStreet& Street, const FMurimClockModel& Clock);
	static bool BindStops(FResident& Row, UMurimResidentSubsystem& Cast, const FMurimFootpaths& Paths);
	static void FinishSeat(FStreet& Street, FResident& Row);
	void MakeBeds();
	using FMoving = TArray<FResident*, TInlineAllocator<5>>;
	FMoving ReserveStops();
	void PlaceStreet(FStreet& Street);
	void Settle(FStreet& Street, FResident& Row);
	void StepResident(FStreet& Street, FResident& Row, double DeltaSeconds);
	void Leave(FStreet& Street, FResident& Row);
	void Arrive(FStreet& Street, FResident& Row);
	void Act(FStreet& Street, FResident& Row);
	void StartBatch(FStreet& Street, FResident& Row, int32 Cycles);
	void Arrange(FStreet& Street, FResident& Row, double DeltaSeconds);
	bool HasPassage(const FResident& Row) const;
	static int32 PassageOf(const FResident& Walker);
	static void Retry(FResident& Row, const TCHAR* What);
	void SetOrder(FStreet& Street, FResident& Row, const FMurimClockModel& Clock, uint64 Seed);

	TArray<FResident> Residents;
	TWeakObjectPtr<UInstancedStaticMeshComponent> Linen;
	bool bOpened = false;
	bool bPlace = true;
#if !UE_BUILD_SHIPPING
	bool bTestLane = false;
#endif
};
