#pragma once

#include "CoreMinimal.h"
#include "MurimResidentAttentionModel.h"
#include "MurimResidentMoveTypes.h"
#include "Residents/MurimResidentLook.h"
#include "Subsystems/WorldSubsystem.h"
#include "MurimResidentSubsystem.generated.h"

class AMurimGameMode;
class AMurimHeroCharacter;
class AMurimResidentActor;
struct FStreamableHandle;

/**
 * The people of Shuangjin (v0.4.0). Loads them behind the title, stands each at their place once, and decides who looks
 * at the hero. They stay through the title and every new session of the same world.
 */
UCLASS()
class MURIMGAME_API UMurimResidentSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override
	{
		return true;
	}

	/** Reads the data and asks for the models without waiting. Only the first call counts. */
	void SummonCast(const FString& OverrideDataPath = FString(), const FString& OverrideLooksPath = FString());
	/** Waits for whatever SummonCast still has under way. For captures and tests, which cannot use half a cast. */
	void FinishCast();
	/** All original arrivals have been attempted. A missing model or catalogue still blocks its variants. */
	bool IsCastReady() const
	{
		return Stage == EStage::Standing;
	}
	/** During setup, add a settled resident (25 to 250) once. Returns null for an existing ID or unavailable model. */
	AMurimResidentActor* AddResident(int32 PopulationId, const FVector& FeetCm, double YawDeg);
#if !UE_BUILD_SHIPPING
	/** Lets the next SummonCast find no model for this person. */
	void HideAssetsForTest(int32 Id)
	{
		HiddenId = Id;
	}
	/** Lets a test world count as the city, so that the cast comes in by itself as it does in the game. */
	void TreatAsHomeForTest()
	{
		bHomeForTest = true;
	}
#endif

	int32 CountResidents() const;
	/** Everybody of the 24 who does not stand, by name. Empty when the cast is whole. */
	FString DescribeAbsent() const;
	/** IDs 1 to 24 always address the original actors, even during a look preview. */
	AMurimResidentActor* FindResident(int32 PopulationId) const;
	/** Applies the named look to the standing actor for its model. Does not spawn or move anybody. */
	bool ApplyLook(int32 LookId);
	/** Clear previews at a session boundary. Additional residents keep their permanent looks. */
	void ResetLooks();
	/** A covered time jump can finish between the cast tick and the next pose update. */
	void ResumeAfterPassTime()
	{
		HoldWhile(false);
	}
	const TArray<TObjectPtr<AMurimResidentActor>>& GetResidents() const
	{
		return Residents;
	}
	const FMurimResidentAttentionModel& GetAttention() const
	{
		return Attention;
	}
	/** Where people look when they look at her. */
	static FVector HeroEyesCm(const AMurimHeroCharacter& Hero);

private:
	enum class EStage : uint8
	{
		Waiting,
		Loading,
		Arriving, // A few each frame
		Standing
	};

	bool IsHome() const;
	bool IsTimeToSummon(const AMurimGameMode* Mode) const;
	void StepArrival(int32 Most);
	AMurimResidentActor* Stand(const FMurimResidentSpec& Resident, const FMurimResidentLook* PermanentLook = nullptr);
	void ReportMissing();
	/** Somebody who arrives where the hero stands lets her walk out before they become solid. */
	void StepBodies(const AMurimGameMode* Mode);
	static bool IsClearOf(const AMurimResidentActor& Person, const AMurimHeroCharacter& Hero);
	void HoldWhile(bool bHeld);
	void ReadShelters(const AMurimGameMode& Mode);
	void StepAttention(double DeltaSeconds, const AMurimGameMode& Mode);
	FMurimResidentSight SightOf(const AMurimResidentActor& Resident, const AMurimHeroCharacter& Hero,
	                            const FVector& EyesCm) const;
#if !UE_BUILD_SHIPPING
	void ApplyForcedLod();
	int32 AppliedLod = -1;
	int32 HiddenId = 0;
	bool bHomeForTest = false;
#endif

	UPROPERTY(Transient)
	TArray<TObjectPtr<AMurimResidentActor>> Residents;

	UPROPERTY(Transient)
	TArray<TObjectPtr<AMurimResidentActor>> NotYetSolid;

	TArray<FMurimResidentSpec> Expected; // Not yet standing
	FMurimResidentLooks LookCatalogue;
	FMurimResidentMovesConfig Moves;
	TArray<FString> Missing;
	TSharedPtr<FStreamableHandle> Loading;
	FMurimResidentAttentionModel Attention;
	TArray<FMurimResidentSight> Sights;
	EStage Stage = EStage::Waiting;
	double SinceLookSec = 0.0;
	bool bHeldNow = false;
};
