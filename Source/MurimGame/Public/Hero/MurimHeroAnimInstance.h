#pragma once

#include "Animation/AnimInstance.h"
#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimReport.h"
#include "MurimHeroTypes.h"
#include "MurimHeroAnimInstance.generated.h"

class UAnimSequence;

/** Poses the hero from FMurimHeroMotion: clips by stride, planted feet, stairs and hair (v0.3.0). No Blueprint graph.
 */
UCLASS(Transient)
class MURIMGAME_API UMurimHeroAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;
	virtual void NativePostEvaluateAnimation() override;

	/**
	 * World position of a foot's sole after the last pose, and whether it is planted. For tests and telemetry.
	 * It is the ground point under the ball, read back from the finished foot bone. While the toes are up it is taken
	 * from the heel that carries the weight, so rolling over a planted foot does not count as moving it.
	 */
	bool GetFootContact(bool bLeft, FVector& OutSoleCm) const;
	/**
	 * The same foot with what the clips asked of it, so that a slip after the hold is lost can be measured too.
	 * False before the first pose. The floor is traced here, in the call, so it costs nothing unless somebody asks.
	 */
	bool GetFootReport(bool bLeft, FMurimHeroFootReport& Out) const;

	/** Poses from this motion instead of the owner's movement component. For tests and captures. */
	void DriveWith(const FMurimHeroMotion& Motion);
	/** Drops every old pose, foothold and strand on the next update, as after a teleport. */
	void SnapPose()
	{
		bSnapPending = true;
	}
	/** How many clips the hero really plays. A clip that was found and then refused does not count. */
	int32 GetClipsInUse() const;
	/** One line for each clip she has to do without, with its name and the reason. */
	void GetUnusedClips(TArray<FString>& OutLines) const;
	const UAnimSequence* GetClip(int32 Index) const
	{
		return Clips.IsValidIndex(Index) ? Clips[Index] : nullptr;
	}
	/** Collects soft object paths of all listed hero clips for async preloading. */
	static void CollectPreloadClipPaths(TArray<FSoftObjectPath>& OutPaths);

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	void LoadClips();
	FVector FindWind() const;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAnimSequence>> Clips; // Indexed by EMurimHeroClip. Null when missing

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMesh> PreparedMesh = nullptr;

	FMurimHeroMotion DrivenMotion;
	FMurimHeroFootReport Reports[2]; // Left, right. Without the floor
	bool bPosed = false;
	bool bOnPiece = false; // Her feet may use the furniture she is stepping off
	bool bDriven = false;
	bool bSnapPending = true;
};
