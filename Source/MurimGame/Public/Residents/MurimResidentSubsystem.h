#pragma once

#include "CoreMinimal.h"
#include "MurimResidentAttentionModel.h"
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
	void SummonCast(const FString& OverrideDataPath = FString());
	/** Waits for whatever SummonCast still has under way. For captures and tests, which cannot use half a cast. */
	void FinishCast();
#if !UE_BUILD_SHIPPING
	/** Lets the next SummonCast find no model for this person. */
	void HideAssetsForTest(int32 Id)
	{
		HiddenId = Id;
	}
#endif

	int32 CountResidents() const;
	AMurimResidentActor* FindResident(int32 Id) const;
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
	void Stand(const FMurimResidentSpec& Resident);
	void ReportMissing();
	void HoldWhile(bool bHeld);
	void ReadShelterOnce(const AMurimGameMode& Mode);
	void StepAttention(double DeltaSeconds, const AMurimGameMode& Mode);
	FMurimResidentSight SightOf(const AMurimResidentActor& Resident, const AMurimHeroCharacter& Hero,
	                            const FVector& EyesCm) const;
#if !UE_BUILD_SHIPPING
	void ApplyForcedLod();
	int32 AppliedLod = -1;
	int32 HiddenId = 0;
#endif

	UPROPERTY(Transient)
	TArray<TObjectPtr<AMurimResidentActor>> Residents;

	TArray<FMurimResidentSpec> Expected; // Not yet standing
	TArray<FString> Missing;
	TSharedPtr<FStreamableHandle> Loading;
	FMurimResidentAttentionModel Attention;
	TArray<FMurimResidentSight> Sights;
	EStage Stage = EStage::Waiting;
	double SinceLookSec = 0.0;
	bool bHeldNow = false;
	bool bShelterRead = false;
};
